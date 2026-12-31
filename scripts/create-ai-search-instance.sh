#!/usr/bin/env bash
# Create the ptipitaka AI Search instance and optionally upload chunk files.
# Requires CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID.
# Token permissions: Account > AI Search:Edit and Account > AI Search:Run.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INSTANCE_ID="${AI_SEARCH_INSTANCE_ID:-ptipitaka-th}"
NAMESPACE="${AI_SEARCH_NAMESPACE:-default}"
CHUNK_DIR="${AI_SEARCH_CHUNK_DIR:-$ROOT/data/autorag-chunks}"
API="https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID:-}/ai-search/namespaces/${NAMESPACE}/instances"

if [[ -z "${CLOUDFLARE_API_TOKEN:-}" || -z "${CLOUDFLARE_ACCOUNT_ID:-}" ]]; then
  echo "Set CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID, then run this script again." >&2
  exit 1
fi

auth_header=( -H "Authorization: Bearer ${CLOUDFLARE_API_TOKEN}" )

echo "Creating AI Search instance ${INSTANCE_ID} with @cf/baai/bge-m3"
create_body="$(cat <<EOF
{
  "id": "${INSTANCE_ID}",
  "embedding_model": "@cf/baai/bge-m3",
  "chunk_size": 512,
  "chunk_overlap": 10,
  "index_method": { "vector": true, "keyword": true },
  "indexing_options": { "keyword_tokenizer": "trigram" },
  "custom_metadata": [
    { "field_name": "url", "data_type": "text" },
    { "field_name": "title", "data_type": "text" }
  ]
}
EOF
)"

create_response="$(curl -sS -X POST "${API}" \
  "${auth_header[@]}" \
  -H "Content-Type: application/json" \
  --data "${create_body}")"
echo "${create_response}"

if [[ "${1:-}" != "--upload" ]]; then
  echo "Instance request finished. Re-run with --upload after chunk files exist in ${CHUNK_DIR}."
  exit 0
fi

manifest="${CHUNK_DIR}/manifest.json"
if [[ ! -f "${manifest}" ]]; then
  echo "Missing ${manifest}. Run python3 scripts/segment-autorag-chunks.py first." >&2
  exit 1
fi

python3 - "${manifest}" "${CHUNK_DIR}" "${API}/${INSTANCE_ID}/items" "${CLOUDFLARE_API_TOKEN}" <<'PY'
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

manifest_path = Path(sys.argv[1])
chunk_dir = Path(sys.argv[2])
upload_url = sys.argv[3]
token = sys.argv[4]
entries = json.loads(manifest_path.read_text(encoding="utf-8"))

def upload(entry: dict) -> None:
    path = chunk_dir / entry["file"]
    boundary = "----ptbAiSearchBoundary"
    metadata = json.dumps({"url": entry["url"], "title": entry["title"]}, ensure_ascii=False)
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="metadata"\r\n\r\n'
        f"{metadata}\r\n"
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{entry["file"]}"\r\n'
        f"Content-Type: text/markdown\r\n\r\n"
    ).encode("utf-8") + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
    request = urllib.request.Request(
        upload_url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    with urllib.request.urlopen(request) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not payload.get("success"):
        raise RuntimeError(payload)

for index, entry in enumerate(entries, start=1):
    for attempt in range(5):
        try:
            upload(entry)
            print(f"uploaded {index}/{len(entries)} {entry['file']}")
            break
        except urllib.error.HTTPError as err:
            if err.code in {429, 500, 502, 503} and attempt < 4:
                time.sleep(2 ** attempt)
                continue
            raise
PY

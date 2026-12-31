#!/usr/bin/env python3
"""Upload autorag chunk files to the ptb-search AI Search instance."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
CHUNK_DIR = ROOT / "data" / "autorag-chunks"
INSTANCE_ID = "ptb-search"
NAMESPACE = "default"
BATCH_SIZE = 100
WORKERS = 6
MAX_ATTEMPTS = 6


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


def upload_one(entry: dict, token: str, upload_url: str) -> tuple[str, str, str | None]:
    path = CHUNK_DIR / entry["file"]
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
    last_error = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not payload.get("success"):
                raise RuntimeError(json.dumps(payload.get("errors"), ensure_ascii=False))
            status = (payload.get("result") or {}).get("status") or "unknown"
            return entry["file"], status, None
        except urllib.error.HTTPError as err:
            body_text = err.read().decode("utf-8", errors="replace")
            last_error = f"HTTP {err.code}: {body_text[:300]}"
            if err.code == 409:
                return entry["file"], "already_exists", None
            retry_after = err.headers.get("Retry-After") if err.headers else None
            if err.code in {429, 500, 502, 503, 504} and attempt < MAX_ATTEMPTS - 1:
                delay = int(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                time.sleep(delay)
                continue
            return entry["file"], "error", last_error
        except Exception as err:  # noqa: BLE001
            last_error = str(err)
            if attempt < MAX_ATTEMPTS - 1:
                time.sleep(2 ** attempt)
                continue
            return entry["file"], "error", last_error
    return entry["file"], "error", last_error


def main() -> int:
    env = load_env()
    token = env.get("CLOUDFLARE_API_TOKEN", "")
    account = env.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not account:
        print("Missing CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID in .env", file=sys.stderr)
        return 1

    manifest = json.loads((CHUNK_DIR / "manifest.json").read_text(encoding="utf-8"))
    upload_url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account}"
        f"/ai-search/namespaces/{NAMESPACE}/instances/{INSTANCE_ID}/items"
    )
    skip = set(sys.argv[1:])
    entries = [entry for entry in manifest if entry["file"] not in skip]
    total = len(manifest)
    uploaded = len(skip)
    errors: list[tuple[str, str]] = []

    print(f"starting remaining={len(entries)} total={total} skip={len(skip)}", flush=True)
    for batch_index, start in enumerate(range(0, len(entries), BATCH_SIZE), start=1):
        batch = entries[start : start + BATCH_SIZE]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futures = [pool.submit(upload_one, entry, token, upload_url) for entry in batch]
            for future in as_completed(futures):
                filename, status, error = future.result()
                if error:
                    errors.append((filename, error))
                    print(f"error {filename} {error}", flush=True)
                else:
                    uploaded += 1
        print(
            f"batch {batch_index} done uploaded={uploaded}/{total} errors={len(errors)}",
            flush=True,
        )

    print(f"finished uploaded={uploaded}/{total} errors={len(errors)}", flush=True)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

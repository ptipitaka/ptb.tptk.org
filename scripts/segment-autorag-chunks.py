#!/usr/bin/env python3
"""Segment ptipitaka Markdown with PyThaiNLP and write AutoRAG chunk files.

Usage:
  python3 scripts/segment-autorag-chunks.py

Output:
  data/autorag-chunks/*.md
  data/autorag-chunks/manifest.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    from pythainlp.tokenize import word_tokenize
except ImportError:
    print("Install PyThaiNLP first: python3 -m pip install pythainlp", file=sys.stderr)
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
OUTPUT_DIR = ROOT / "data" / "autorag-chunks"
MAX_CHARS = 800

VUE_COMPONENT_RE = re.compile(
    r"</?(?:PtbParagraph|PtbList|PtbListItem|PtbFootnote|PtbSubtitle|PtbTipitakaRef|ImageLightbox)[^>]*>"
)
HTML_TAG_RE = re.compile(r"</?[a-z][^>]*>", re.I)
ATTRS_RE = re.compile(r"\{[^}]*\}")
FRONTMATTER_RE = re.compile(r"^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
THAI_RE = re.compile(r"[\u0E00-\u0E7F]")


def collect_md_files(directory: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(directory.rglob("*.md")):
        if any(part in {".vitepress", "node_modules", "public"} for part in path.parts):
            continue
        files.append(path)
    return files


def build_rewrites() -> dict[str, str]:
    mapping = {
        "00-speech-of-appreciation/index.md": "speech-of-appreciation/index.md",
        "01-preface/index.md": "preface/index.md",
        "02-introduction/index.md": "introduction/index.md",
        "03-buddhist-council-illustration/index.md": "buddhist-council-illustration/index.md",
        "04-tipitaka-structure/index.md": "tipitaka-structure/index.md",
        "05-abbreviations/index.md": "abbreviations/index.md",
        "06-part-1-knowledge-of-the-tipitaka/what-is-the-tipitaka/index.md":
            "part-1-knowledge-of-the-tipitaka/what-is-the-tipitaka/index.md",
        "06-part-1-knowledge-of-the-tipitaka/buddhist-councils/index.md":
            "part-1-knowledge-of-the-tipitaka/buddhist-councils/index.md",
        "06-part-1-knowledge-of-the-tipitaka/structure-of-each-pitaka/index.md":
            "part-1-knowledge-of-the-tipitaka/structure-of-each-pitaka/index.md",
        "07-part-2-historical-documents/index.md": "part-2-historical-documents/index.md",
        "07-part-2-historical-documents/section-1/index.md":
            "part-2-historical-documents/section-1/index.md",
        "07-part-2-historical-documents/section-2/index.md":
            "part-2-historical-documents/section-2/index.md",
        "07-part-2-historical-documents/section-3/index.md":
            "part-2-historical-documents/section-3/index.md",
        "08-part-3-tipitaka-selected-passages/index.md": "part-3-tipitaka-selected-passages/index.md",
        "08-part-3-tipitaka-selected-passages/vinaya-pitaka/index.md":
            "part-3-tipitaka-selected-passages/vinaya-pitaka/index.md",
        "08-part-3-tipitaka-selected-passages/digha-nikaya/index.md":
            "part-3-tipitaka-selected-passages/digha-nikaya/index.md",
        "08-part-3-tipitaka-selected-passages/majjhima-nikaya/index.md":
            "part-3-tipitaka-selected-passages/majjhima-nikaya/index.md",
        "08-part-3-tipitaka-selected-passages/samyutta-nikaya/index.md":
            "part-3-tipitaka-selected-passages/samyutta-nikaya/index.md",
        "08-part-3-tipitaka-selected-passages/anguttara-nikaya/index.md":
            "part-3-tipitaka-selected-passages/anguttara-nikaya/index.md",
        "08-part-3-tipitaka-selected-passages/khuddaka-nikaya/index.md":
            "part-3-tipitaka-selected-passages/khuddaka-nikaya/index.md",
        "08-part-3-tipitaka-selected-passages/abhidhamma-pitaka/index.md":
            "part-3-tipitaka-selected-passages/abhidhamma-pitaka/index.md",
        "09-part-4-tipitaka-digest/index.md": "part-4-tipitaka-digest/index.md",
        "11-on-academic-notes/index.md": "on-academic-notes/index.md",
        "12-biography-sujib-punyanubhab/index.md": "biography-sujib-punyanubhab/index.md",
        "13-working-committee/index.md": "working-committee/index.md",
        "14-peoples-tipitaka-foundation/index.md": "peoples-tipitaka-foundation/index.md",
    }
    word_index = "10-part-5-word-index"
    mapping[f"{word_index}/index.md"] = "word-index/index.md"
    for cat in [
        "key-doctrines",
        "doctrinal-terms",
        "persons",
        "scriptures",
        "vinaya-terms",
        "places",
    ]:
        mapping[f"{word_index}/{cat}/index.md"] = f"word-index/{cat}/index.md"
    for slug in [
        "buddha",
        "bhikkhu",
        "bhikkhuni",
        "rulers",
        "maha-amatya",
        "gahapati",
        "upasaka",
        "upasika",
        "devas",
        "other-sects",
    ]:
        mapping[f"{word_index}/persons/{slug}/index.md"] = f"word-index/persons/{slug}/index.md"
    for pitaka in ["vinaya-pitaka", "sutta-pitaka", "abhidhamma-pitaka"]:
        stem = pitaka.replace("-pitaka", "")
        mapping[f"09-part-4-tipitaka-digest/{pitaka}/{stem}-structure.md"] = (
            f"part-4-tipitaka-digest/{pitaka}/{stem}-structure.md"
        )
    mapping["09-part-4-tipitaka-digest/sutta-pitaka/suttanta-structure.md"] = (
        "part-4-tipitaka-digest/sutta-pitaka/suttanta-structure.md"
    )
    for nikaya in [
        "digha-nikaya",
        "majjhima-nikaya",
        "samyutta-nikaya",
        "anguttara-nikaya",
        "khuddaka-nikaya",
    ]:
        stem = nikaya.replace("-nikaya", "")
        mapping[f"09-part-4-tipitaka-digest/sutta-pitaka/{nikaya}/{stem}-structure.md"] = (
            f"part-4-tipitaka-digest/sutta-pitaka/{nikaya}/{stem}-structure.md"
        )
    for volume in range(1, 46):
        pad = f"{volume:02d}"
        if volume <= 8:
            mapping[f"09-part-4-tipitaka-digest/vinaya-pitaka/vol-{pad}.md"] = (
                f"part-4-tipitaka-digest/vinaya-pitaka/vol-{pad}.md"
            )
        elif volume <= 33:
            nikaya = (
                "digha-nikaya"
                if volume <= 11
                else "majjhima-nikaya"
                if volume <= 14
                else "samyutta-nikaya"
                if volume <= 19
                else "anguttara-nikaya"
                if volume <= 24
                else "khuddaka-nikaya"
            )
            mapping[f"09-part-4-tipitaka-digest/sutta-pitaka/{nikaya}/vol-{pad}.md"] = (
                f"part-4-tipitaka-digest/sutta-pitaka/{nikaya}/vol-{pad}.md"
            )
        else:
            mapping[f"09-part-4-tipitaka-digest/abhidhamma-pitaka/vol-{pad}.md"] = (
                f"part-4-tipitaka-digest/abhidhamma-pitaka/vol-{pad}.md"
            )
    return mapping


def extract_word_index_text(text: str) -> str:
    text = re.sub(
        r'<PtbWordIndexEntry\b[^>]*\bterm="([^"]*)"[^>]*\bdesc="([^"]*)"[^>]*>',
        r" \1 \2 ",
        text,
    )
    return re.sub(r'<PtbWordIndexLink\b[^>]*\blabel="([^"]*)"[^>]*\/?>', r" \1 ", text)


def strip_vue_and_html(text: str) -> str:
    text = extract_word_index_text(text)
    text = VUE_COMPONENT_RE.sub(" ", text)
    text = re.sub(r"</?PtbWordIndex(?:Entry|Link|Refs)[^>]*>", " ", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = ATTRS_RE.sub(" ", text)
    text = text.replace("**", "").replace("__", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_heading_text(raw: str) -> str:
    raw = re.sub(r"<PtbFootnote>[\s\S]*?</PtbFootnote>", "", raw)
    return ATTRS_RE.sub("", raw).replace("**", "").strip()


def extract_frontmatter_title(frontmatter: str) -> str:
    match = re.search(r"(?:^|\r?\n)title:\s*(.+)\r?(?=\n|$)", frontmatter)
    if not match:
        return ""
    title = match.group(1).strip()
    if not title or title.startswith("|") or title.startswith(">"):
        return ""
    if (title.startswith('"') and title.endswith('"')) or (
        title.startswith("'") and title.endswith("'")
    ):
        title = title[1:-1]
    return title.strip()


def build_url(rel_path: str, rewrites: dict[str, str]) -> str:
    rewritten = rewrites.get(rel_path, rel_path)
    return "/" + rewritten.replace("/index.md", "/").removesuffix(".md")


def segment_thai(text: str) -> str:
    if not THAI_RE.search(text):
        return text
    words = word_tokenize(text, engine="newmm", keep_whitespace=False)
    return " ".join(word for word in words if word.strip())


def split_long_text(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= MAX_CHARS:
            parts.append(remaining)
            break
        cut = remaining.rfind(" ", 0, MAX_CHARS)
        if cut < MAX_CHARS // 2:
            cut = MAX_CHARS
        parts.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()
    return [part for part in parts if part]


def chunk_markdown(rel_path: str, content: str, rewrites: dict[str, str]) -> list[dict[str, str]]:
    frontmatter_match = FRONTMATTER_RE.match(content)
    frontmatter = frontmatter_match.group(0) if frontmatter_match else ""
    frontmatter_title = extract_frontmatter_title(frontmatter)
    body = content[len(frontmatter) :] if frontmatter else content
    base_url = build_url(rel_path, rewrites)
    chunks: list[dict[str, str]] = []
    current_heading = ""
    current_anchor = ""
    buffer: list[str] = []

    def flush() -> None:
        text = strip_vue_and_html("\n".join(buffer))
        buffer.clear()
        title = current_heading or frontmatter_title or rel_path
        source = text or title
        if len(source) < 8:
            return
        url = f"{base_url}#{current_anchor}" if current_anchor else base_url
        for part in split_long_text(segment_thai(source)):
            chunks.append({"url": url, "title": title, "text": part})

    for line in body.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            flush()
            raw_heading = heading.group(2)
            current_heading = extract_heading_text(raw_heading)
            anchor_match = re.search(r"\{#([^\s}]+)", raw_heading)
            current_anchor = anchor_match.group(1) if anchor_match else ""
        else:
            buffer.append(line)
    flush()
    return chunks


def main() -> None:
    rewrites = build_rewrites()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUTPUT_DIR.glob("*"):
        if old.is_file():
            old.unlink()

    manifest: list[dict[str, str]] = []
    index = 0
    for path in collect_md_files(DOCS_DIR):
        rel_path = path.relative_to(DOCS_DIR).as_posix()
        content = path.read_text(encoding="utf-8")
        for chunk in chunk_markdown(rel_path, content, rewrites):
            index += 1
            filename = f"chunk-{index:04d}.md"
            (OUTPUT_DIR / filename).write_text(
                f"# {chunk['title']}\n\n{chunk['text']}\n",
                encoding="utf-8",
            )
            manifest.append(
                {
                    "file": filename,
                    "url": chunk["url"],
                    "title": chunk["title"],
                }
            )

    (OUTPUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(manifest)} chunks to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

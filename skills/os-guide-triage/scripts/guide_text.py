"""Extract a solution guide PDF to text once, then find quotes and terms in it.

Usage:
    python guide_text.py extract <guide.pdf> <out_dir>
    python guide_text.py find <out_dir> "<quote or term>" [--offset N] [--all]

`extract` writes `pages.jsonl` (one {"pdf_page", "text"} object per page) and
`meta.json` (source path, sha256, page count). `find` matches after normalizing
whitespace, curly quotes, and dashes, case-insensitively, across page breaks.
`--offset` converts PDF page numbers to the guide's printed page numbers
(printed = pdf - offset). `--all` lists every occurrence instead of the first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

_TRANSLATE = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
        "\u00ad": "",
    }
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_TRANSLATE)).strip().lower()


def extract(pdf_path: Path, out_dir: Path) -> None:
    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit("pypdf is not installed. Run: python -m pip install pypdf")

    out_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(pdf_path))
    with (out_dir / "pages.jsonl").open("w", encoding="utf-8") as handle:
        for index, page in enumerate(reader.pages, start=1):
            record = {"pdf_page": index, "text": page.extract_text() or ""}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    meta = {
        "source": str(pdf_path.resolve()),
        "sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest().upper(),
        "pages": len(reader.pages),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


def load_pages(out_dir: Path) -> list[tuple[int, str]]:
    pages_file = out_dir / "pages.jsonl"
    if not pages_file.exists():
        sys.exit(f"{pages_file} not found. Run `extract` first.")
    with pages_file.open(encoding="utf-8") as handle:
        return [(record["pdf_page"], normalize(record["text"])) for record in map(json.loads, handle)]


def find(out_dir: Path, needle: str, offset: int, find_all: bool) -> int:
    pages = load_pages(out_dir)
    corpus_parts: list[str] = []
    starts: list[tuple[int, int]] = []
    position = 0
    for pdf_page, text in pages:
        starts.append((position, pdf_page))
        corpus_parts.append(text)
        position += len(text) + 1
    corpus = " ".join(corpus_parts)

    target = normalize(needle)
    hits: list[int] = []
    cursor = corpus.find(target)
    while cursor != -1:
        hits.append(cursor)
        if not find_all:
            break
        cursor = corpus.find(target, cursor + 1)

    if not hits:
        print(f"NOT FOUND: {needle!r}")
        return 1

    for hit in hits:
        pdf_page = next(page for start, page in reversed(starts) if start <= hit)
        context = corpus[max(0, hit - 60) : hit + len(target) + 60]
        print(f"pdf {pdf_page} / printed {pdf_page - offset}: ...{context}...")
    print(f"{len(hits)} occurrence(s)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    extract_cmd = sub.add_parser("extract")
    extract_cmd.add_argument("pdf", type=Path)
    extract_cmd.add_argument("out_dir", type=Path)

    find_cmd = sub.add_parser("find")
    find_cmd.add_argument("out_dir", type=Path)
    find_cmd.add_argument("needle")
    find_cmd.add_argument("--offset", type=int, default=0)
    find_cmd.add_argument("--all", action="store_true", dest="find_all")

    args = parser.parse_args()
    if args.command == "extract":
        extract(args.pdf, args.out_dir)
        return 0
    return find(args.out_dir, args.needle, args.offset, args.find_all)


if __name__ == "__main__":
    sys.exit(main())

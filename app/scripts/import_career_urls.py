"""
Import company career URLs into app/data/career_urls.txt.

Accepts plain text/CSV files and extracts any http/https URL per line.

Usage:
  python -m app.scripts.import_career_urls --input C:\\data\\company_urls.txt
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from app.core.config import get_settings

URL_PATTERN = re.compile(r"https?://[^\s,;]+", flags=re.IGNORECASE)


def _read_urls(path: Path) -> list[str]:
    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        urls.extend(URL_PATTERN.findall(line))
    deduped: list[str] = []
    seen: set[str] = set()
    for url in urls:
        key = url.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(url.strip())
    return deduped


def main() -> None:
    parser = argparse.ArgumentParser(description="Import career URLs into configured catalog file.")
    parser.add_argument("--input", required=True, help="Path to input text/csv with URLs.")
    parser.add_argument(
        "--output",
        required=False,
        help="Optional output file path. Defaults to CAREER_PAGE_URLS_FILE from settings.",
    )
    args = parser.parse_args()

    settings = get_settings()
    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    output_path = (
        Path(args.output).expanduser()
        if args.output
        else Path(settings.CAREER_PAGE_URLS_FILE)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    incoming = _read_urls(input_path)
    existing: list[str] = []
    if output_path.exists():
        existing = _read_urls(output_path)
    existing_keys = {e.lower() for e in existing}
    merged = existing + [url for url in incoming if url.lower() not in existing_keys]

    output_path.write_text("\n".join(merged) + ("\n" if merged else ""), encoding="utf-8")
    print(
        f"Imported URLs: new={len(merged)-len(existing)} total={len(merged)} output={output_path}"
    )


if __name__ == "__main__":
    main()

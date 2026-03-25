#!/usr/bin/env python3
"""
Query CNINFO announcement metadata and save a manifest for review.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cninfo_common import dedupe_announcements, fetch_announcements, load_queries


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Query CNINFO announcement metadata.")
    parser.add_argument("--query", action="append", default=[], help="Repeatable query keyword.")
    parser.add_argument("--queries-file", help="UTF-8 text file with one query per line.")
    parser.add_argument(
        "--date-range",
        default="2024-01-01~2026-03-25",
        help='CNINFO seDate format such as "2024-01-01~2026-03-25".',
    )
    parser.add_argument("--category", default="", help="Optional CNINFO category filter.")
    parser.add_argument("--page-size", type=int, default=30, help="Items per page.")
    parser.add_argument("--max-pages", type=int, default=10, help="Maximum pages per query.")
    parser.add_argument("--sleep-seconds", type=float, default=0.4, help="Pause between pages.")
    parser.add_argument("--column", help="Optional explicit column override.")
    parser.add_argument("--plate", help="Optional explicit plate override.")
    parser.add_argument(
        "--output",
        default="cninfo-query-manifest.json",
        help="Manifest JSON output path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    queries = load_queries(args.query, args.queries_file)
    if not queries:
        print("No queries provided. Use --query or --queries-file.", file=sys.stderr)
        return 1

    all_items = []
    errors = []
    for query in queries:
        try:
            items = fetch_announcements(
                query=query,
                date_range=args.date_range,
                category=args.category,
                page_size=args.page_size,
                max_pages=args.max_pages,
                sleep_seconds=args.sleep_seconds,
                column=args.column,
                plate=args.plate,
            )
            all_items.extend(items)
        except Exception as exc:  # pragma: no cover - best effort manifesting
            errors.append({"query": query, "error": str(exc)})

    deduped = dedupe_announcements(all_items)
    manifest = {
        "queries": queries,
        "dateRange": args.date_range,
        "category": args.category,
        "count": len(deduped),
        "errorCount": len(errors),
        "errors": errors,
        "announcements": deduped,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote manifest to {output_path}")
    print(f"Total unique announcements: {len(deduped)}")
    if errors:
        print(f"Errors: {len(errors)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

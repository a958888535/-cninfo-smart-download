#!/usr/bin/env python3
"""
Smart CNINFO downloader that selects latest or corrected reports before downloading.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cninfo_common import (
    DEFAULT_EXCLUDE_KEYWORDS,
    announcement_filename,
    dedupe_announcements,
    download_file,
    ensure_directory,
    fetch_announcements,
    load_queries,
    select_announcements,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch query, filter, and download CNINFO reports.",
    )
    parser.add_argument("--query", action="append", default=[], help="Repeatable query keyword.")
    parser.add_argument("--queries-file", help="UTF-8 text file with one query per line.")
    parser.add_argument(
        "--report-keyword",
        action="append",
        default=[],
        help="Repeatable report-title keyword such as 年度报告 or ESG.",
    )
    parser.add_argument(
        "--exclude-keyword",
        action="append",
        default=[],
        help="Repeatable title exclusion keyword.",
    )
    parser.add_argument(
        "--date-range",
        default="2024-01-01~2026-03-25",
        help='CNINFO seDate format such as "2024-01-01~2026-03-25".',
    )
    parser.add_argument("--category", default="", help="Optional CNINFO category filter.")
    parser.add_argument(
        "--prefer",
        choices=["corrected-first", "latest-only", "all-matches"],
        default="corrected-first",
        help="How to resolve multiple versions of the same logical report.",
    )
    parser.add_argument("--page-size", type=int, default=30, help="Items per page.")
    parser.add_argument("--max-pages", type=int, default=10, help="Maximum pages per query.")
    parser.add_argument("--sleep-seconds", type=float, default=0.4, help="Pause between pages.")
    parser.add_argument("--column", help="Optional explicit column override.")
    parser.add_argument("--plate", help="Optional explicit plate override.")
    parser.add_argument(
        "--output-dir",
        default="downloads/cninfo",
        help="Directory for downloaded files.",
    )
    parser.add_argument(
        "--manifest",
        default="downloads/cninfo/manifest.json",
        help="Path to manifest JSON.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Do not download files.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    queries = load_queries(args.query, args.queries_file)
    if not queries:
        print("No queries provided. Use --query or --queries-file.", file=sys.stderr)
        return 1

    output_dir = ensure_directory(Path(args.output_dir))
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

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
        except Exception as exc:  # pragma: no cover - operational manifesting
            errors.append({"query": query, "error": str(exc)})

    deduped = dedupe_announcements(all_items)
    exclude_keywords = list(DEFAULT_EXCLUDE_KEYWORDS)
    for keyword in args.exclude_keyword:
        if keyword and keyword not in exclude_keywords:
            exclude_keywords.append(keyword)

    selected, skipped = select_announcements(
        items=deduped,
        report_keywords=args.report_keyword,
        exclude_keywords=exclude_keywords,
        prefer=args.prefer,
    )

    download_results = []
    if not args.dry_run:
        for item in selected:
            url = item.get("downloadUrl") or ""
            filename = announcement_filename(item)
            destination = output_dir / filename
            result = {
                "announcementId": item.get("announcementId"),
                "title": item.get("announcementTitle"),
                "path": str(destination),
                "status": "pending",
            }
            try:
                download_file(url, destination)
                result["status"] = "downloaded"
            except Exception as exc:  # pragma: no cover - operational manifesting
                result["status"] = "failed"
                result["error"] = str(exc)
                errors.append(
                    {
                        "query": item.get("query"),
                        "announcementId": item.get("announcementId"),
                        "error": str(exc),
                    }
                )
            download_results.append(result)

    manifest = {
        "queries": queries,
        "dateRange": args.date_range,
        "category": args.category,
        "prefer": args.prefer,
        "reportKeywords": args.report_keyword,
        "excludeKeywords": exclude_keywords,
        "dryRun": args.dry_run,
        "rawCount": len(deduped),
        "selectedCount": len(selected),
        "skippedCount": len(skipped),
        "errorCount": len(errors),
        "errors": errors,
        "selected": selected,
        "skipped": skipped,
        "downloads": download_results,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote manifest to {manifest_path}")
    print(f"Selected announcements: {len(selected)}")
    if args.dry_run:
        print("Dry run only. No files downloaded.")
    else:
        downloaded = sum(1 for item in download_results if item["status"] == "downloaded")
        print(f"Downloaded files: {downloaded}/{len(download_results)}")

    if errors:
        print(f"Errors recorded: {len(errors)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

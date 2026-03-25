#!/usr/bin/env python3
"""
Shared helpers for CNINFO querying and smart selection.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

API_URL = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
DOWNLOAD_PREFIX = "https://static.cninfo.com.cn/"
DEFAULT_TIMEOUT = 30

DEFAULT_HEADERS = {
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "https://www.cninfo.com.cn",
    "Referer": "https://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
}

DEFAULT_EXCLUDE_KEYWORDS = ["摘要", "英文版", "取消"]
STRONG_CORRECTION_MARKERS = ["修正版", "更正版", "更新后", "更正后", "修订后"]
MEDIUM_CORRECTION_MARKERS = ["补充更正", "修订", "更正", "补充"]
TITLE_CLEANUP_PATTERNS = [
    r"[（(【\[]?(修正版|更正版|更新后|更正后|修订后|补充更正|修订版|更正版|修订|更正|补充)[】)\]]?",
    r"\s+",
    r"[`~!@#$%^&*_\-+=|\\/:;\"'<>,.?，。；：、·]",
]


def infer_market(query: str) -> Tuple[str, str]:
    text = query.strip()
    if re.fullmatch(r"\d{6}", text):
        if text.startswith(("600", "601", "603", "605", "688", "689", "900")):
            return "sse", "sh"
        if text.startswith(("430", "831", "832", "833", "834", "835", "836", "837", "838", "839", "870", "871", "872", "873", "920")):
            return "neeq", "bj"
    return "szse", "sz"


def build_payload(
    query: str,
    page_num: int,
    page_size: int,
    date_range: str,
    category: str,
    column: Optional[str] = None,
    plate: Optional[str] = None,
) -> Dict[str, str]:
    inferred_column, inferred_plate = infer_market(query)
    return {
        "pageNum": str(page_num),
        "pageSize": str(page_size),
        "column": column or inferred_column,
        "tabName": "fulltext",
        "plate": plate or inferred_plate,
        "stock": "",
        "searchkey": query,
        "secid": "",
        "category": category,
        "trade": "",
        "seDate": date_range,
        "sortName": "",
        "sortType": "",
        "isHLtitle": "true",
    }


def post_json(url: str, data: Dict[str, str], timeout: int = DEFAULT_TIMEOUT) -> Dict:
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    request = urllib.request.Request(url, data=encoded, headers=DEFAULT_HEADERS, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def fetch_announcements(
    query: str,
    date_range: str,
    category: str = "",
    page_size: int = 30,
    max_pages: int = 10,
    sleep_seconds: float = 0.4,
    column: Optional[str] = None,
    plate: Optional[str] = None,
) -> List[Dict]:
    results: List[Dict] = []
    seen_ids = set()
    for page_num in range(1, max_pages + 1):
        payload = build_payload(
            query=query,
            page_num=page_num,
            page_size=page_size,
            date_range=date_range,
            category=category,
            column=column,
            plate=plate,
        )
        response = post_json(API_URL, payload)
        batch = response.get("announcements") or []
        if not batch:
            break
        for item in batch:
            announcement_id = str(item.get("announcementId") or "")
            if announcement_id in seen_ids:
                continue
            seen_ids.add(announcement_id)
            normalized = dict(item)
            normalized["query"] = query
            normalized["downloadUrl"] = build_download_url(item)
            results.append(normalized)
        if len(batch) < page_size:
            break
        time.sleep(sleep_seconds)
    return results


def build_download_url(item: Dict) -> str:
    adjunct_url = (item.get("adjunctUrl") or "").lstrip("/")
    return urllib.parse.urljoin(DOWNLOAD_PREFIX, adjunct_url)


def parse_timestamp(value) -> int:
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    match = re.search(r"(\d{13}|\d{10})", text)
    if match:
        digits = match.group(1)
        return int(digits)
    return 0


def correction_score(title: str) -> int:
    score = 0
    for marker in STRONG_CORRECTION_MARKERS:
        if marker in title:
            score += 200
    for marker in MEDIUM_CORRECTION_MARKERS:
        if marker in title:
            score += 100
    return score


def should_exclude(title: str, exclude_keywords: Sequence[str]) -> bool:
    return any(keyword and keyword in title for keyword in exclude_keywords)


def matches_report_keywords(title: str, report_keywords: Sequence[str]) -> bool:
    if not report_keywords:
        return True
    return any(keyword and keyword in title for keyword in report_keywords)


def canonical_title(title: str) -> str:
    text = title or ""
    for pattern in TITLE_CLEANUP_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    return text.lower()


def group_key(item: Dict) -> str:
    sec_code = str(item.get("secCode") or item.get("secCodeFull") or "").strip()
    sec_name = str(item.get("secName") or "").strip()
    title = str(item.get("announcementTitle") or "")
    return "|".join([sec_code, sec_name, canonical_title(title)])


def dedupe_announcements(items: Iterable[Dict]) -> List[Dict]:
    result: List[Dict] = []
    seen_ids = set()
    for item in items:
        announcement_id = str(item.get("announcementId") or "")
        if announcement_id in seen_ids:
            continue
        seen_ids.add(announcement_id)
        result.append(item)
    return result


def select_announcements(
    items: Sequence[Dict],
    report_keywords: Sequence[str],
    exclude_keywords: Sequence[str],
    prefer: str,
) -> Tuple[List[Dict], List[Dict]]:
    kept: List[Dict] = []
    skipped: List[Dict] = []
    for item in items:
        title = str(item.get("announcementTitle") or "")
        if should_exclude(title, exclude_keywords):
            skipped_item = dict(item)
            skipped_item["skipReason"] = "excluded-by-title-keyword"
            skipped.append(skipped_item)
            continue
        if not matches_report_keywords(title, report_keywords):
            skipped_item = dict(item)
            skipped_item["skipReason"] = "missing-report-keyword"
            skipped.append(skipped_item)
            continue
        kept.append(dict(item))

    if prefer == "all-matches":
        for item in kept:
            item["selectionReason"] = "kept-by-all-matches-policy"
        return kept, skipped

    grouped: Dict[str, List[Dict]] = defaultdict(list)
    for item in kept:
        grouped[group_key(item)].append(item)

    selected: List[Dict] = []
    for _, bucket in grouped.items():
        ordered = sorted(bucket, key=_sort_key_for(prefer), reverse=True)
        winner = dict(ordered[0])
        winner["selectionReason"] = selection_reason(prefer, ordered[0])
        selected.append(winner)
        for loser in ordered[1:]:
            skipped_item = dict(loser)
            skipped_item["skipReason"] = "not-top-of-group"
            skipped.append(skipped_item)

    selected.sort(key=_sort_key_for("latest-only"), reverse=True)
    return selected, skipped


def _sort_key_for(prefer: str):
    def sort_key(item: Dict):
        title = str(item.get("announcementTitle") or "")
        timestamp = parse_timestamp(item.get("announcementTime"))
        announcement_id = str(item.get("announcementId") or "")
        try:
            numeric_id = int(re.sub(r"\D", "", announcement_id) or "0")
        except ValueError:
            numeric_id = 0
        if prefer == "corrected-first":
            return (correction_score(title), timestamp, numeric_id)
        return (timestamp, correction_score(title), numeric_id)

    return sort_key


def selection_reason(prefer: str, item: Dict) -> str:
    title = str(item.get("announcementTitle") or "")
    if prefer == "corrected-first" and correction_score(title) > 0:
        return "selected-as-latest-corrected-or-revised-version"
    if prefer == "corrected-first":
        return "selected-as-latest-item-without-stronger-correction-marker"
    return "selected-as-latest-matching-item"


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[<>:\"/\\\\|?*]+", "_", name).strip(" .")
    return cleaned or "cninfo-file"


def announcement_filename(item: Dict) -> str:
    sec_code = str(item.get("secCode") or item.get("secCodeFull") or "").strip()
    sec_name = str(item.get("secName") or "").strip()
    title = str(item.get("announcementTitle") or "announcement").strip()
    announcement_id = str(item.get("announcementId") or "").strip()
    suffix = Path(str(item.get("adjunctUrl") or "")).suffix or ".pdf"
    base = "_".join(part for part in [sec_code, sec_name, title, announcement_id] if part)
    return safe_filename(base) + suffix


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def download_file(url: str, output_path: Path, timeout: int = DEFAULT_TIMEOUT) -> None:
    request = urllib.request.Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        content = response.read()
    output_path.write_bytes(content)


def load_queries(direct_queries: Sequence[str], queries_file: Optional[str]) -> List[str]:
    queries = [query.strip() for query in direct_queries if query and query.strip()]
    if queries_file:
        for line in Path(queries_file).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                queries.append(stripped)
    deduped: List[str] = []
    seen = set()
    for query in queries:
        if query in seen:
            continue
        seen.add(query)
        deduped.append(query)
    return deduped

#!/usr/bin/env python3
"""Collect Oracle's public job requisitions from Oracle Recruiting Cloud."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

CAREERS_URL = "https://careers.oracle.com/en/sites/jobsearch/jobs"
LIST_PATH = "/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
DETAIL_PATH = "/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails"


def get_json(url: str, retries: int = 4) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; layoff-hiring-research/1.0)",
        "ora-irc-cx-userid": str(uuid.uuid4()),
        "ora-irc-language": "en",
        "Content-Type": "application/vnd.oracle.adf.resourceitem+json;charset=utf-8",
    }
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=45) as response:
                return json.load(response)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    return {}


def resolve_site() -> tuple[str, str]:
    req = urllib.request.Request(CAREERS_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=45) as response:
        html = response.read().decode("utf-8", "replace")
    base = re.search(r'data-apibaseurl="([^"]+)"', html)
    site = re.search(r'data-sitenumber="([^"]+)"', html, re.I)
    if not base or not site:
        raise RuntimeError("Could not resolve Oracle Recruiting Cloud API host/site number")
    return base.group(1).rstrip("/"), site.group(1)


def collect_listings(base: str, site: str, page_size: int) -> tuple[list[dict], int]:
    jobs, offset, total = [], 0, None
    expand = "requisitionList.workLocation,requisitionList.otherWorkLocations,requisitionList.secondaryLocations,flexFieldsFacet.values,requisitionList.requisitionFlexFields"
    while total is None or offset < total:
        finder = f"findReqs;siteNumber={site},limit={page_size},offset={offset}"
        url = f"{base}{LIST_PATH}?onlyData=true&expand={expand}&finder={finder}"
        payload = get_json(url)
        item = (payload.get("items") or [{}])[0]
        page = item.get("requisitionList") or []
        total = int(item.get("TotalJobsCount") or 0)
        if not page:
            break
        jobs.extend(page)
        offset += len(page)
        print(f"Listings: {offset}/{total}", flush=True)
        time.sleep(0.35)
    return jobs, int(total or len(jobs))


def collect_detail(base: str, site: str, job_id: str) -> dict:
    finder = f'ById;Id="{job_id}",siteNumber={site}'
    url = f"{base}{DETAIL_PATH}?expand=all&onlyData=true&finder={finder}"
    items = get_json(url).get("items") or []
    time.sleep(0.30)
    return items[0] if items else {}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--page-size", type=int, default=200)
    parser.add_argument("--include-details", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--workers", type=int, default=3, choices=(1, 2, 3))
    args = parser.parse_args()
    raw_dir = Path(args.raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    collected_at = datetime.now(timezone.utc).isoformat()
    base, site = resolve_site()
    listings, displayed_total = collect_listings(base, site, args.page_size)
    details: dict[str, dict] = {}
    failures: list[str] = []
    if args.include_details:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            future_map = {pool.submit(collect_detail, base, site, str(j.get("Id"))): str(j.get("Id")) for j in listings}
            for count, future in enumerate(concurrent.futures.as_completed(future_map), 1):
                job_id = future_map[future]
                try:
                    details[job_id] = future.result()
                except Exception:
                    failures.append(job_id)
                if count % 100 == 0 or count == len(future_map):
                    print(f"Details: {count}/{len(future_map)} (failures: {len(failures)})", flush=True)
    merged = []
    for listing in listings:
        job_id = str(listing.get("Id"))
        merged.append({**listing, **details.get(job_id, {}), "_listing": listing})
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot = {
        "metadata": {"careers_url": CAREERS_URL, "api_base": base, "site_number": site, "collection_date_utc": collected_at, "total_jobs_displayed": displayed_total, "records_collected": len(merged), "detail_failures": failures},
        "jobs": merged,
    }
    out = raw_dir / f"oracle_jobs_{stamp}.json"
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    (raw_dir / "oracle_jobs_latest.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()

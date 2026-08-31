#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import html
import json
import re
from datetime import date
from pathlib import Path
from classify_jobs import classify, classify_business_unit, load_rules

FIELDS = ["Company", "Job Title", "Job ID", "Job Family", "Sub-Function", "Business Unit / Product Area", "Location", "City", "Country", "Experience Level", "Employment Type", "Skills/Keywords", "AI Related", "Cloud Related", "Engineering Related", "Date Posted", "Posted Timestamp (UTC)", "Job URL", "Collection Date", "Job Status"]


def plain(value: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def flex(job: dict) -> dict[str, str]:
    return {str(x.get("Prompt")): str(x.get("Value") or "") for x in job.get("requisitionFlexFields") or []}


def locations(job: dict) -> tuple[str, str, str]:
    primary = plain(job.get("PrimaryLocation"))
    country = plain(job.get("PrimaryLocationCountry"))
    extras = []
    for group in ("workLocation", "otherWorkLocations", "secondaryLocations"):
        for loc in job.get(group) or []:
            name = plain(loc.get("Name") or loc.get("LocationName") or loc.get("PrimaryLocation"))
            if name:
                extras.append(name)
    all_locations = list(dict.fromkeys([x for x in [primary, *extras] if x]))
    city = primary.split(",")[0].strip() if "," in primary else ""
    return "; ".join(all_locations), city, country


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="data/raw/oracle_jobs_latest.json")
    p.add_argument("--output", default="data/processed/oracle_job_openings.csv")
    p.add_argument("--config", default="config/job_family_keywords.json")
    args = p.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    rules = load_rules(args.config)
    collection_date = payload["metadata"]["collection_date_utc"][:10]
    rows, seen = [], set()
    for job in payload.get("jobs", []):
        job_id = str(job.get("Id") or "").strip()
        if not job_id or job_id in seen:
            continue
        seen.add(job_id)
        fx = flex(job)
        skill_values = [plain(x.get("Skill") or x.get("Name")) for x in job.get("skills") or []]
        classification_text = " ".join([plain(job.get("Title")), plain(job.get("Category")), plain(job.get("JobFunction")), " ".join(skill_values)])
        family, ai, cloud, eng = classify(classification_text, rules)
        business_unit = classify_business_unit(plain(job.get("Title")), rules)
        location, city, country = locations(job)
        rows.append({
            "Company": "Oracle", "Job Title": plain(job.get("Title")), "Job ID": job_id,
            "Job Family": family, "Sub-Function": plain(job.get("Category") or job.get("JobFunction")), "Business Unit / Product Area": business_unit,
            "Location": location, "City": city, "Country": country,
            "Experience Level": fx.get("Years", ""), "Employment Type": fx.get("Job Type", "") or plain(job.get("WorkerType") or job.get("JobType")),
            "Skills/Keywords": "; ".join(dict.fromkeys([x for x in skill_values if x]))[:32000],
            "AI Related": "Yes" if ai else "No", "Cloud Related": "Yes" if cloud else "No", "Engineering Related": "Yes" if eng else "No",
            "Date Posted": str(job.get("ExternalPostedStartDate") or job.get("PostedDate") or "")[:10],
            "Posted Timestamp (UTC)": str(job.get("ExternalPostedStartDate") or ""),
            "Job URL": f"https://careers.oracle.com/en/sites/jobsearch/job/{job_id}",
            "Collection Date": collection_date or date.today().isoformat(), "Job Status": "Open"
        })
    out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    meta = {**payload["metadata"], "normalized_records": len(rows), "duplicate_job_ids_removed": len(payload.get("jobs", [])) - len(rows)}
    out.with_suffix(".metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Normalized {len(rows)} unique openings to {out}")


if __name__ == "__main__":
    main()

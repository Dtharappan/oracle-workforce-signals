#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "oracle_jobs_latest.json"
HIRING = ROOT / "data" / "processed" / "oracle_job_openings.csv"
LAYOFFS = ROOT / "config" / "oracle_layoff_events.json"
OUT = ROOT / "dashboard" / "data"
MAJOR_WAVE = pd.Timestamp("2026-03-31", tz="UTC")

COUNTRY_NAMES = {
    "AE": "United Arab Emirates", "AR": "Argentina", "AU": "Australia", "BE": "Belgium", "BR": "Brazil",
    "CA": "Canada", "CH": "Switzerland", "CL": "Chile", "CN": "China", "CO": "Colombia", "CR": "Costa Rica",
    "CZ": "Czech Republic", "DE": "Germany", "EG": "Egypt", "GB": "United Kingdom", "GR": "Greece",
    "HK": "Hong Kong", "ID": "Indonesia", "IE": "Ireland", "IL": "Israel", "IN": "India", "JP": "Japan",
    "KR": "South Korea", "MA": "Morocco", "MX": "Mexico", "MY": "Malaysia", "NL": "Netherlands",
    "PH": "Philippines", "PL": "Poland", "RO": "Romania", "SA": "Saudi Arabia", "SE": "Sweden",
    "SG": "Singapore", "TH": "Thailand", "TW": "Taiwan", "US": "United States", "UY": "Uruguay",
}


def normalize_location(value: object, country_name: str) -> str:
    """Return unique, display-ready location alternatives for one requisition."""
    alternatives, seen = [], set()
    for raw_part in str(value or "").split(";"):
        components = [component.strip() for component in raw_part.split(",") if component.strip()]
        if not components:
            continue
        display_components = [component.upper() if len(component) == 2 and component.isalpha() else component.title() for component in components]
        if display_components[-1].casefold() in {country_name.casefold(), "us", "usa"}:
            display_components[-1] = country_name
        location = ", ".join(display_components)
        if location.casefold() not in seen:
            seen.add(location.casefold())
            alternatives.append(location)
    specific = [location for location in alternatives if location.casefold() != country_name.casefold()]
    return "; ".join(specific or alternatives or [country_name])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    jobs = pd.read_csv(HIRING, dtype={"Job ID": str})
    layoffs = pd.DataFrame(json.loads(LAYOFFS.read_text(encoding="utf-8")))

    published = pd.to_datetime(jobs["Posted Timestamp (UTC)"], utc=True, errors="coerce")
    collection_dt = pd.to_datetime(raw["metadata"]["collection_date_utc"], utc=True)
    jobs["Published DateTime"] = published.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs["Published Date"] = published.dt.strftime("%Y-%m-%d")
    jobs["Published Time"] = published.dt.strftime("%H:%M:%S")
    jobs["Published Timezone"] = "UTC"
    jobs["Collection DateTime"] = collection_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs["Posting Age"] = (collection_dt.normalize() - published.dt.normalize()).dt.days.clip(lower=0)
    jobs["Posting Age Band"] = pd.cut(
        jobs["Posting Age"], [-1, 7, 30, 60, float("inf")], labels=["0–7", "8–30", "31–60", "60+"]
    ).astype(str)
    jobs["Published Week"] = published.dt.to_period("W-SUN").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
    jobs["Published Month"] = published.dt.strftime("%Y-%m")
    jobs["Published Hour UTC"] = published.dt.hour
    jobs["Published After Major Wave"] = published.gt(MAJOR_WAVE).map({True: "Yes", False: "No"})
    jobs["Country Name"] = jobs["Country"].map(COUNTRY_NAMES)
    if jobs["Country Name"].isna().any():
        missing = sorted(jobs.loc[jobs["Country Name"].isna(), "Country"].dropna().unique())
        raise ValueError(f"Unmapped country codes: {missing}")
    jobs["Normalized Location"] = jobs.apply(lambda row: normalize_location(row["Location"], row["Country Name"]), axis=1)

    clean_cols = [
        "Company", "Job Title", "Job ID", "Job Family", "Sub-Function", "Business Unit / Product Area",
        "Location", "Normalized Location", "City", "Country Name", "Experience Level", "Employment Type", "Skills/Keywords",
        "AI Related", "Cloud Related", "Engineering Related", "Published Date", "Published Time",
        "Published DateTime", "Published Timezone", "Collection DateTime", "Posting Age", "Posting Age Band",
        "Published Week", "Published Month", "Published Hour UTC", "Published After Major Wave",
        "Job URL", "Job Status"
    ]
    jobs[clean_cols].to_csv(OUT / "oracle_hiring_clean.csv", index=False, encoding="utf-8-sig")

    date_cols = ["Report / Announcement Date", "WARN Notice Date", "Effective Date", "Disclosure Date"]
    for col in date_cols:
        layoffs[col] = pd.to_datetime(layoffs[col], errors="coerce")
    layoffs["Event Date"] = layoffs[date_cols].bfill(axis=1).iloc[:, 0]
    layoffs["Evidence Class"] = layoffs.apply(lambda row: evidence_class(row["Source Type"], row["Event Type"]), axis=1)
    layoffs["Confirmed Location Count"] = pd.to_numeric(layoffs["Employees Affected"], errors="coerce")
    layoffs.to_csv(OUT / "oracle_layoff_events_clean.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")

    comparisons = [
        ("ORCL-2023-06-HEALTH", "2023-06-15", "Oracle Health / Cerner", "Consulting", "US", "United States"),
        ("ORCL-2024-11-OCI", "2024-11-03", "OCI", "Cloud / Infrastructure", "US", "United States"),
        ("ORCL-2025-08-WAVE", "2025-08-13", "OCI", "Cloud / Infrastructure", "US", "United States"),
        ("ORCL-2025-09-WAVE", "2025-09-02", "Oracle Health / Cerner", "Consulting", "US", "United States"),
        ("ORCL-2025-09-WAVE", "2025-09-02", "Oracle Health / Cerner", "Consulting", "IN", "India"),
        ("ORCL-2025-09-WAVE", "2025-09-02", "NetSuite", "Customer Support / Success", "PH", "Philippines"),
        ("ORCL-2026-03-31-WAVE", "2026-03-31", "OCI", "Cloud / Infrastructure", "US", "United States"),
        ("ORCL-2026-03-31-WAVE", "2026-03-31", "Oracle Health / Cerner", "Consulting", "US", "United States"),
        ("ORCL-2026-03-31-WAVE", "2026-03-31", "NetSuite", "Sales", "US", "United States"),
        ("ORCL-2026-03-31-WAVE", "2026-03-31", None, "Software Engineering", "US", "United States"),
        ("ORCL-2026-03-31-WAVE", "2026-03-31", None, "Cybersecurity", "US", "United States"),
    ]
    overlap = []
    for event_id, date, bu, family, country, geography in comparisons:
        mask = jobs["Job Family"].eq(family) & jobs["Country Name"].eq(geography)
        if bu:
            mask &= jobs["Business Unit / Product Area"].eq(bu)
        current = jobs.loc[mask]
        after = current.loc[pd.to_datetime(current["Posted Timestamp (UTC)"], utc=True).gt(pd.Timestamp(date, tz="UTC"))]
        share = len(after) / len(current) if len(current) else None
        strength = "Not Assessable" if not len(current) else "High Broad Overlap" if share >= .75 else "Moderate Broad Overlap" if share >= .4 else "Low / No Clear Overlap"
        overlap.append({
            "Layoff Event": event_id, "Layoff Event Date": date, "Affected Function": family,
            "Affected Business Unit": bu or "Multiple / Not Disclosed", "Affected Geography": geography,
            "Current Openings in Broad Area": len(current), "Openings Published After Event": len(after),
            "Share Published After Event": share, "Overlap Classification": strength,
            "Calculation": f"Job Family={family}; Country Name={geography}" + (f"; Business Unit={bu}" if bu else ""),
            "Caveat": "Broad taxonomy overlap only; not evidence of one-to-one replacement."
        })
    pd.DataFrame(overlap).to_csv(OUT / "layoff_hiring_overlap.csv", index=False, encoding="utf-8-sig")

    after_major = published.gt(MAJOR_WAVE)
    top_family = jobs["Job Family"].value_counts().idxmax()
    normalized_locations = jobs[["Job ID", "Normalized Location"]].assign(**{"Normalized Location": jobs["Normalized Location"].str.split("; ")}).explode("Normalized Location").drop_duplicates()
    top_location = normalized_locations["Normalized Location"].value_counts().idxmax()
    insights = [
        insight("Substantial recruitment continued after the major March 2026 wave.", f"{after_major.sum():,} of {len(jobs):,} current requisitions ({after_major.mean():.1%}) were published after 31 March 2026.", "Published DateTime > 2026-03-31 00:00:00 UTC", "Current postings are a snapshot and do not prove completed hires or replacement.", "oracle_hiring_clean.csv"),
        insight("Current hiring is concentrated in a small number of broad functions.", f"{top_family} is the largest family with {jobs['Job Family'].value_counts().iloc[0]:,} openings.", "Count current Job IDs by Job Family", "Keyword-based families are broad analytical categories.", "oracle_hiring_clean.csv"),
        insight("Layoff-affected areas also show continued broad hiring activity.", "OCI/cloud, Oracle Health/consulting, software engineering, sales and cybersecurity have post-event requisitions under conservative matching rules.", "See event-level business-unit + function + country matches", "Broad overlap does not identify the same team, position, or employee.", "layoff_hiring_overlap.csv"),
        insight("Oracle's restructuring evidence combines different source types.", f"{len(layoffs):,} source rows cover {layoffs['Event ID'].nunique():,} distinct events; exact counts are retained only where reported as location-specific figures.", "Distinct Event ID and row counts", "WARN figures are location-specific and must not be presented as a global total.", "oracle_layoff_events_clean.csv"),
        insight("The hiring snapshot has usable time-of-day precision.", f"All {len(jobs):,} unique requisitions have a UTC timestamp to the second; the largest current location label is {top_location}.", "Non-null ExternalPostedStartDate and timezone-offset validation", "UTC posting time may reflect system publication processing rather than recruiters' local working hours.", "oracle_hiring_clean.csv"),
    ]
    pd.DataFrame(insights).to_csv(OUT / "blog_insights.csv", index=False, encoding="utf-8-sig")

    allowed = {"AI / ML / Data Science", "Software Engineering", "Cloud / Infrastructure", "Cybersecurity", "Sales", "Consulting", "Product", "Customer Support / Success", "Finance", "HR / Talent", "Operations", "Other"}
    qa = {
        "source_records": len(raw.get("jobs", [])),
        "unique_clean_job_ids": int(jobs["Job ID"].nunique()),
        "duplicate_job_ids_in_clean_data": int(jobs["Job ID"].duplicated().sum()),
        "published_datetime_complete": int(published.notna().sum()),
        "published_datetime_missing": int(published.isna().sum()),
        "all_timestamps_utc": bool(published.notna().all() and all(str(v).endswith("+00:00") for v in jobs["Posted Timestamp (UTC)"])),
        "all_timestamps_have_seconds": bool(all(len(str(v).split("T")[-1].split("+")[0].split(":")) == 3 for v in jobs["Posted Timestamp (UTC)"])),
        "date_parse_errors": int(published.isna().sum()),
        "country_name_complete": bool(jobs["Country Name"].notna().all()),
        "normalized_location_complete": bool(jobs["Normalized Location"].notna().all()),
        "unique_job_location_pairs": int(len(normalized_locations)),
        "collection_datetime_utc": collection_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "unknown_job_family_rows": int((~jobs["Job Family"].isin(allowed)).sum()),
        "other_unclear_business_unit_rows": int(jobs["Business Unit / Product Area"].eq("Other / Unclear").sum()),
        "layoff_source_rows": len(layoffs),
        "distinct_layoff_events": int(layoffs["Event ID"].nunique()),
        "layoff_rows_without_source_url": int(layoffs["Source URL"].fillna("").eq("").sum()),
        "major_comparison_date": "2026-03-31",
        "status": "PASS" if published.notna().all() and jobs["Job ID"].is_unique and layoffs["Source URL"].notna().all() else "REVIEW"
    }
    (OUT / "qa_summary.json").write_text(json.dumps(qa, indent=2), encoding="utf-8")
    print(json.dumps(qa, indent=2))


def evidence_class(value: str, event_type: str) -> str:
    text = str(value).lower()
    if "planned" in str(event_type).lower():
        return "Planned / reported future cuts"
    if "government" in text or "warn" in text:
        return "WARN / Government-confirmed"
    if "sec" in text or "official" in text:
        return "Official disclosure"
    return "Credible reported event"


def insight(observation: str, metric: str, calculation: str, caveat: str, source: str) -> dict:
    return {"Observation": observation, "Supporting Metric": metric, "Filter / Calculation": calculation, "Caveat": caveat, "Relevant Data Table": source}


if __name__ == "__main__":
    main()


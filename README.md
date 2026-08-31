# Layoff vs. Hiring Investigation

A modular, source-auditable pipeline for comparing announced workforce reductions with current hiring. Oracle is the first company; collectors for other companies can feed the same normalized CSV schema and workbook builder.

The manager-ready interactive dashboard is in `dashboard/`. See `dashboard/README.md` for its exact run commands, derived datasets, findings, and limitations.

## Oracle careers-site investigation

- **Platform:** Oracle Recruiting Cloud / Oracle Fusion HCM Candidate Experience.
- **How jobs load:** the `/jobs` page is an application shell. Its HTML exposes `data-apibaseurl=https://eeho.fa.us2.oraclecloud.com:443` and `data-sitenumber=CX_45001`; live jobs are requested as JSON after page load.
- **Listings endpoint:** `GET {api_base}/hcmRestApi/resources/latest/recruitingCEJobRequisitions` with `finder=findReqs;siteNumber=CX_45001,limit=200,offset=N`, `onlyData=true`, and location/flex-field expansions.
- **Details endpoint:** `GET {api_base}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails` with `finder=ById;Id="JOB_ID",siteNumber=CX_45001`, `expand=all`, and `onlyData=true`.
- **Pagination:** `limit` and `offset` are placed inside `finder`; collection stops at the feed's `TotalJobsCount`. The outer `hasMore` value is not used.
- **Reliability:** technically reliable for a public snapshot because it is the structured feed used by the official site and requires no login. It is not a contractual public API; Oracle can change fields, identifiers, limits, or access behavior.
- **Available fields:** requisition ID/title, category/job function, primary/secondary locations, country code, posting date, short/full descriptions, qualifications, responsibilities, flex fields such as experience and job type, structured skills when supplied, and canonical job URL.
- **Posting recency:** the workbook calculates `Posting Age (Days)` as collection date minus published date and groups each posting into `0–7`, `8–30`, `31–60`, or `60+` day bands. This keeps the age calculation tied to the auditable collection snapshot.
- **Exact publication time:** `Posted Timestamp (UTC)` comes directly from Oracle Recruiting Cloud's `ExternalPostedStartDate` field. It is retained to the second and displayed in UTC; the separate `Date Posted` column remains available for date-based analysis.
- **Limitations:** some fields are null; some locations are country-level; `NumberOfOpenings` is often absent (one posting is therefore counted as one advertised opening); jobs can change during a long collection; keyword classification is indicative rather than definitive; detail requests are throttled and limited to three concurrent workers.

No authentication, anti-bot bypass, or restricted partner endpoint is used.

## Project layout

```text
data/raw/          timestamped and latest source JSON
data/processed/    normalized CSV and collection metadata
output/            generated workbook
src/               collector, normalizer/classifier, workbook builder
config/            reusable taxonomy and flag keywords
```

## Run

From this directory:

```powershell
python src\collect_oracle_jobs.py --raw-dir data\raw --include-details --workers 3
python src\normalize_jobs.py --input data\raw\oracle_jobs_latest.json --output data\processed\oracle_job_openings.csv --config config\job_family_keywords.json
node src\build_workbook.mjs
```

For a faster, less complete snapshot, pass `--no-include-details`; fields that depend on the details call will remain blank or rely on listing text.

## Layoff-source and overlap treatment

- `config/oracle_layoff_events.json` stores the reusable event-level evidence, including source type and confidence.
- Exact employee counts are populated only for location-specific WARN records. Reported phrases such as “hundreds” or “thousands” remain text and are not converted into invented counts.
- Oracle's FY2026 decline from about 162,000 to 141,000 employees is shown separately as a net workforce change, never as a layoff-event count.
- The workbook contains eight consolidated events/timeline entries and 22 evidence rows. The principal hiring comparison date is 31 March 2026.
- `LAYOFF_HIRING_OVERLAP` compares current requisitions by business unit, function, geography, and publication date. These are broad taxonomy matches; a requisition is not proof of a completed hire or one-for-one replacement.
- Business-unit tags are deliberately conservative and require explicit title keywords for OCI, Oracle Health/Cerner, NetSuite, or Oracle Cloud. Ambiguous postings remain `Other / Unclear`.

The seven generated sheets are `COMPANY_SUMMARY`, `LAYOFF_EVENTS`, `JOB_OPENINGS`, `LAYOFF_HIRING_OVERLAP`, `LAYOFF_TIMELINE`, `DATA_COLLECTION_LOG`, and `FUNCTION_MAPPING`.


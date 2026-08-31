# Oracle Workforce Signals Dashboard

Interactive dashboard built from the preserved 17 August 2026 Oracle careers snapshot and the sourced Oracle layoff/restructuring event table.

## Exact run commands

From the project root (`layoff_hiring_investigation`):

```powershell
& "C:\Users\DIYA\AppData\Local\Programs\Python\Python39\python.exe" dashboard\build_dashboard_data.py
& "C:\Users\DIYA\AppData\Local\Programs\Python\Python39\Scripts\streamlit.exe" run dashboard\app.py --server.port 8511
```

Then open `http://localhost:8511`.

Required Python packages: `streamlit`, `pandas`, `numpy`, and `plotly`.

## Timestamp provenance

- Oracle Recruiting Cloud field: `ExternalPostedStartDate`.
- Source precision: calendar date plus hours, minutes, and seconds.
- Timezone: every preserved value has an explicit `+00:00` offset, so it is UTC.
- Completeness: all 2,145 deduplicated openings have the same timestamp precision.
- `Collection DateTime` comes from snapshot metadata (`2026-08-17T08:54:00Z`) and is kept separate from publication time.
- Dashboard aggregations use `Published DateTime`, never collection time.

## Dashboard sections

1. Executive Overview
2. Hiring Timeline
3. Hiring by Function
4. Hiring by Geography
5. Layoff Timeline

The implemented Layoff vs Hiring page is temporarily hidden from navigation; its code and derived overlap data are retained for later use.

The global hiring filter covers the publication date range. Layoff pages also provide event and evidence-confidence controls where relevant.

## Derived data

- `data/oracle_hiring_clean.csv`: one row per unique current Job ID, with full Country Name, deduplicated Normalized Location alternatives, publication timestamps, Collection DateTime, and posting-age fields.
- `data/oracle_layoff_events_clean.csv`: source-level layoff evidence with an analytical Event Date and Evidence Class.
- `data/layoff_hiring_overlap.csv`: conservative event/function/business-unit/geography comparisons.
- `data/blog_insights.csv`: data-backed observations with metrics, calculations, caveats, and source-table references.
- `data/qa_summary.json`: validation results.

## Key findings

- 2,145 unique current openings were present in the preserved snapshot.
- 2,111 openings (98.4%) were published after 31 March 2026.
- Cloud / Infrastructure is the largest job family with 890 openings, followed by Software Engineering with 351 and Consulting with 197.
- The dataset contains 37 normalized country names and 222 openings published within seven days of collection.
- Conservative broad matches show continued post-event hiring in several layoff-affected functions and business areas.

## Limitations

- The dashboard describes current requisitions, not completed hires.
- Broad overlap does not establish one-to-one replacement of laid-off workers.
- WARN counts are location-specific and are never presented as Oracle's global layoff total.
- Business-unit tagging is title-based and intentionally conservative; ambiguous records remain `Other / Unclear`.
- UTC time-of-day may reflect system publication processing rather than a recruiter's local working hours.
- Jobs can be amended or removed after the preserved snapshot.






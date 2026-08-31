from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
if not hasattr(np, "bool8"):
    np.bool8 = np.bool_
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MAJOR_WAVE = pd.Timestamp("2026-03-31", tz="UTC")
NAV = ["Executive Overview", "Hiring Timeline", "Hiring by Function", "Hiring by Geography", "Layoff Timeline"]
COLORS = ["#2DD4BF", "#60A5FA", "#A78BFA", "#F59E0B", "#F472B6", "#34D399", "#FB7185", "#94A3B8"]

st.set_page_config(page_title="Oracle Workforce Signals", page_icon="◈", layout="wide")
st.markdown("""
<style>
  .stApp {background: #07111f; color: #e8eef7;}
  [data-testid="stSidebar"] {background: #0b1728; border-right: 1px solid #20344d;}
  [data-testid="stSidebar"] label,
  [data-testid="stSidebar"] label p,
  [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
  [data-testid="stSidebar"] .stCaption,
  [data-testid="stSidebar"] small {color:#C9D7E8 !important; opacity:1 !important;}
  [data-testid="stSidebar"] [role="radiogroup"] label p {color:#DCE7F3 !important; font-weight:500;}
  [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {color:#FFFFFF !important; font-weight:700;}
  [data-testid="stSidebar"] hr {border-color:#29415D !important;}
  [data-testid="stMetric"] {background: linear-gradient(145deg,#10243a,#0d1b2e); border:1px solid #263d58; border-radius:14px; padding:14px 16px; box-shadow:0 8px 24px #02071155;}
  [data-testid="stMetricLabel"] {color:#9fb2c8; font-size:.8rem;}
  [data-testid="stMetricValue"] {color:#f4f8fc;}
  h1,h2,h3 {letter-spacing:-.025em; color:#f4f8fc !important;}
  .eyebrow {color:#2dd4bf;font-weight:700;letter-spacing:.13em;font-size:.75rem;text-transform:uppercase;}
  .subtle {color:#9fb2c8;font-size:.92rem;}
  .callout {background:#0d2135;border-left:4px solid #2dd4bf;border-radius:8px;padding:14px 16px;margin:8px 0 18px;}
  .warning {background:#2a210f;border-left-color:#f59e0b;}
  div[data-testid="stDataFrame"] {border:1px solid #20344d;border-radius:10px;overflow:hidden;}
  .stTabs [data-baseweb="tab-list"] {gap:8px;}
  .stTabs [data-baseweb="tab"] {background:#10243a;border-radius:8px;color:#b7c6d8;padding:8px 14px;}
  .stTabs [aria-selected="true"] {background:#143550;color:#fff;}
  [data-testid="stWidgetLabel"] p,
  [data-testid="stWidgetLabel"] label,
  [data-testid="stCaptionContainer"] p {color:#DCE7F3 !important; opacity:1 !important;}
  [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
  [data-testid="stSidebar"] .stCaptionContainer p {color:#C9D7E8 !important; opacity:1 !important;}
  [data-testid="stDownloadButton"] button {background:#143550 !important;border:1px solid #60A5FA !important;color:#FFFFFF !important;}
  [data-testid="stDownloadButton"] button:hover {background:#1B496B !important;border-color:#93C5FD !important;}
  [data-testid="stDownloadButton"] button p,
  [data-testid="stDownloadButton"] button span {color:#FFFFFF !important;font-weight:650 !important;opacity:1 !important;}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_data():
    jobs = pd.read_csv(DATA / "oracle_hiring_clean.csv", dtype={"Job ID": str})
    jobs["Published DateTime"] = pd.to_datetime(jobs["Published DateTime"], utc=True)
    jobs["Collection DateTime"] = pd.to_datetime(jobs["Collection DateTime"], utc=True)
    jobs["Published Date"] = jobs["Published DateTime"].dt.date
    jobs["Published DateTime IST"] = jobs["Published DateTime"].dt.tz_convert("Asia/Kolkata")
    jobs["Published Date IST"] = jobs["Published DateTime IST"].dt.strftime("%Y-%m-%d")
    jobs["Published Time IST"] = jobs["Published DateTime IST"].dt.strftime("%I:%M:%S %p")
    layoffs = pd.read_csv(DATA / "oracle_layoff_events_clean.csv")
    layoffs["Event Date"] = pd.to_datetime(layoffs["Event Date"], errors="coerce")
    overlap = pd.read_csv(DATA / "layoff_hiring_overlap.csv")
    qa = json.loads((DATA / "qa_summary.json").read_text(encoding="utf-8"))
    return jobs, layoffs, overlap, qa


jobs, layoffs, overlap, qa = load_data()

with st.sidebar:
    st.markdown('<div class="eyebrow">Oracle investigation</div>', unsafe_allow_html=True)
    st.title("Workforce Signals")
    page = st.radio("Dashboard section", NAV, label_visibility="collapsed")
    st.divider()
    min_date, max_date = jobs["Published Date"].min(), jobs["Published Date"].max()
    date_range = st.date_input("Published date range", (min_date, max_date), min_value=min_date, max_value=max_date)
    st.divider()
    st.caption(f"Snapshot collected {qa['collection_datetime_utc']} · UTC")


def filtered_jobs(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if len(date_range) == 2:
        out = out[out["Published Date"].between(date_range[0], date_range[1])]
    return out


def theme(fig, height=430):
    text_color = "#F4F8FC"
    secondary_text = "#C9D7E8"
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=58, b=28),
        paper_bgcolor="#07111f",
        plot_bgcolor="#0b1728",
        font=dict(color=text_color, size=13),
        title_font=dict(color=text_color, size=18),
        legend=dict(font=dict(color=text_color, size=13), title_font=dict(color=text_color), bgcolor="rgba(7,17,31,.82)"),
        legend_title_text="",
        hoverlabel=dict(bgcolor="#10243A", bordercolor="#60A5FA", font=dict(color="#FFFFFF")),
    )
    fig.update_xaxes(gridcolor="#29415D", zerolinecolor="#29415D", tickfont=dict(color=secondary_text), title_font=dict(color=text_color))
    fig.update_yaxes(gridcolor="#29415D", zerolinecolor="#29415D", tickfont=dict(color=secondary_text), title_font=dict(color=text_color))
    fig.update_annotations(font_color=text_color)
    fig.update_coloraxes(colorbar=dict(tickfont=dict(color=secondary_text), title_font=dict(color=text_color)))
    return fig


def header(title, subtitle):
    st.markdown('<div class="eyebrow">Oracle workforce signals · 17 Aug 2026 snapshot</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="subtle">{subtitle}</div>', unsafe_allow_html=True)


def metric_row(df):
    after = df["Published DateTime"].gt(MAJOR_WAVE).sum()
    cols = st.columns(5)
    cols[0].metric("Current openings", f"{len(df):,}")
    cols[1].metric("Countries hiring", f"{df['Country Name'].nunique():,}")
    cols[2].metric("Published last 7 days", f"{(df['Posting Age'] <= 7).sum():,}")
    cols[3].metric("Published last 30 days", f"{(df['Posting Age'] <= 30).sum():,}")
    cols[4].metric("After Mar-2026 wave", f"{after:,}", f"{after/len(df):.1%}" if len(df) else None)


df = filtered_jobs(jobs)

if page == "Executive Overview":
    header("Oracle workforce signals", "Current recruiting activity viewed alongside sourced layoff and restructuring events.")
    metric_row(df)
    cols = st.columns(5)
    top_family = df["Job Family"].value_counts().index[0] if len(df) else "—"
    top_location = (df[["Job ID", "Normalized Location"]].assign(**{"Normalized Location": df["Normalized Location"].str.split("; ")}).explode("Normalized Location").drop_duplicates()["Normalized Location"].value_counts().index[0]) if len(df) else "—"
    cols[0].metric("Top hiring function", "Cloud / Infra" if top_family == "Cloud / Infrastructure" else top_family, help=top_family)
    cols[1].metric("Top geography", top_location, help=top_location)
    cols[2].metric("AI / ML openings", f"{df['AI Related'].eq('Yes').sum():,}")
    cols[3].metric("Cloud / infrastructure", f"{df['Job Family'].eq('Cloud / Infrastructure').sum():,}")
    cols[4].metric("Software engineering", f"{df['Job Family'].eq('Software Engineering').sum():,}")
    left, right = st.columns([1.15, .85])
    with left:
        daily = df.groupby("Published DateTime").size().resample("D").sum().reset_index(name="Jobs")
        fig = px.area(daily, x="Published DateTime", y="Jobs", title="Current openings by publication date", color_discrete_sequence=[COLORS[0]])
        fig.add_vline(x=MAJOR_WAVE.timestamp()*1000, line_dash="dash", line_color="#F59E0B", annotation_text="31 Mar 2026 wave")
        st.plotly_chart(theme(fig), use_container_width=True)
    with right:
        fam = df["Job Family"].value_counts().head(8).sort_values().reset_index(); fam.columns=["Job Family","Openings"]
        st.plotly_chart(theme(px.bar(fam,x="Openings",y="Job Family",orientation="h",title="Largest hiring functions",color="Openings",color_continuous_scale=["#173B57",COLORS[0]])), use_container_width=True)
    share = df["Published DateTime"].gt(MAJOR_WAVE).mean() if len(df) else 0
    st.markdown(f'<div class="callout"><b>Data-backed reading.</b> Oracle has {len(df):,} current requisitions in the selected view; {share:.1%} were published after 31 March 2026. Recruiting is concentrated in {top_family}. This pattern is consistent with simultaneous restructuring and continued hiring, but it does not demonstrate one-to-one replacement.</div>', unsafe_allow_html=True)

elif page == "Hiring Timeline":
    header("Hiring timeline", "Exact Oracle publication timestamps drive every aggregation on this page.")
    metric_row(df)
    day, week, month, hour = st.tabs(["By date", "By week", "By month", "Time of day (IST)"])
    with day:
        x=df.groupby(df["Published DateTime"].dt.floor("D")).size().reset_index(name="Jobs")
        st.plotly_chart(theme(px.bar(x,x="Published DateTime",y="Jobs",title="Jobs published by date",color_discrete_sequence=[COLORS[0]])),use_container_width=True)
    with week:
        x=df.groupby(df["Published DateTime"].dt.to_period("W-SUN").apply(lambda p:p.start_time)).size().reset_index(name="Jobs")
        st.plotly_chart(theme(px.line(x,x="Published DateTime",y="Jobs",markers=True,title="Jobs published by week",color_discrete_sequence=[COLORS[1]])),use_container_width=True)
    with month:
        x=df.groupby(df["Published DateTime"].dt.strftime("%Y-%m")).size().reset_index(name="Jobs")
        st.plotly_chart(theme(px.bar(x,x="Published DateTime",y="Jobs",title="Jobs published by month",color_discrete_sequence=[COLORS[2]])),use_container_width=True)
    with hour:
        hour_labels = [f"{(h % 12) or 12}:00 {'AM' if h < 12 else 'PM'}" for h in range(24)]
        x = df.groupby(df["Published DateTime IST"].dt.hour).size().reindex(range(24), fill_value=0).reset_index(name="Jobs")
        x["Time (IST)"] = hour_labels
        fig = px.bar(x, x="Time (IST)", y="Jobs", title="Publication time-of-day distribution (IST)", color_discrete_sequence=[COLORS[3]])
        fig.update_xaxes(categoryorder="array", categoryarray=hour_labels, tickangle=-45, title="Posted time (IST)")
        st.plotly_chart(theme(fig), use_container_width=True)
        st.caption("Times are converted from Oracle's UTC publication timestamp to India Standard Time (UTC+05:30). They show when the requisition was published, although automated processing may influence the time.")
    st.dataframe(df[["Job ID","Job Title","Published Date IST","Published Time IST","Published DateTime","Job Family","Country Name","Normalized Location","Job URL"]].sort_values("Published DateTime",ascending=False),width="stretch",height=420,column_config={"Job URL":st.column_config.LinkColumn("Job URL"),"Published DateTime":st.column_config.DatetimeColumn("Source DateTime (UTC)",format="YYYY-MM-DD HH:mm:ss [UTC]")})

elif page == "Hiring by Function":
    header("Hiring by function", "Rank, share, and publication trend across the standardized job-family taxonomy.")
    counts=df["Job Family"].value_counts().reset_index();counts.columns=["Job Family","Openings"];counts["Share"]=counts["Openings"]/len(df) if len(df) else 0
    a,b=st.columns([.9,1.1])
    with a: st.plotly_chart(theme(px.bar(counts.sort_values("Openings"),x="Openings",y="Job Family",orientation="h",title="Current openings by function",text="Openings",color="Openings",color_continuous_scale=["#173B57",COLORS[0]])),use_container_width=True)
    with b: st.plotly_chart(theme(px.pie(counts.head(9),values="Openings",names="Job Family",title="Share of current openings",hole=.55,color_discrete_sequence=COLORS)),use_container_width=True)
    majors=counts.head(6)["Job Family"]
    trend=df[df["Job Family"].isin(majors)].groupby([df["Published DateTime"].dt.to_period("W").apply(lambda p:p.start_time),"Job Family"]).size().reset_index(name="Jobs")
    st.plotly_chart(theme(px.line(trend,x="Published DateTime",y="Jobs",color="Job Family",title="Weekly publication trend by major function",color_discrete_sequence=COLORS),500),use_container_width=True)
    st.dataframe(counts.style.format({"Share":"{:.1%}"}),width="stretch",hide_index=True)

elif page == "Hiring by Geography":
    header("Hiring by geography", "Country concentration in the current Oracle requisition snapshot. Every posting is counted once in its country bucket.")
    country=df.groupby("Country Name")["Job ID"].nunique().nlargest(15).reset_index(name="Openings")
    country_fig=px.bar(country.sort_values("Openings"),x="Openings",y="Country Name",orientation="h",title="Current openings by country",text="Openings",color_discrete_sequence=[COLORS[1]])
    country_fig.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(theme(country_fig,560),use_container_width=True)
    geo=df.assign(Geography=df["Country Name"].where(df["Country Name"].isin(["United States","India"]),"Other")).groupby([df["Published DateTime"].dt.to_period("W").apply(lambda p:p.start_time),"Geography"])["Job ID"].nunique().reset_index(name="Jobs")
    st.plotly_chart(theme(px.line(geo,x="Published DateTime",y="Jobs",color="Geography",title="United States vs India vs other — weekly publication trend",color_discrete_sequence=COLORS),500),use_container_width=True)

elif page == "Layoff Timeline":
    header("Layoff and restructuring timeline", "Source rows remain distinct so location-specific WARN counts are not mistaken for a global total.")
    c1,c2=st.columns(2)
    event_filter=c1.multiselect("Layoff event",sorted(layoffs["Event ID"].unique()))
    evidence_filter=c2.multiselect("Evidence confidence",sorted(layoffs["Evidence Confidence"].unique()))
    ldf=layoffs.copy()
    if event_filter:ldf=ldf[ldf["Event ID"].isin(event_filter)]
    if evidence_filter:ldf=ldf[ldf["Evidence Confidence"].isin(evidence_filter)]
    timeline_counts=ldf.groupby(["Event Date","Evidence Class"]).size().reset_index(name="Evidence rows")
    st.plotly_chart(theme(px.scatter(timeline_counts,x="Event Date",y="Evidence Class",size="Evidence rows",color="Evidence Class",title="Event chronology by evidence class",color_discrete_sequence=COLORS),430),use_container_width=True)
    cols=["Event Date","Event ID","Event Type","Location / City","Country","Functions / Teams Affected","Business Unit","Confirmed Location Count","Evidence Class","Evidence Confidence","Source Name","Source URL","Notes"]
    st.dataframe(ldf[cols].sort_values("Event Date"),width="stretch",height=520,column_config={"Source URL":st.column_config.LinkColumn("Source")})
    st.markdown('<div class="callout warning"><b>Count discipline.</b> Numeric WARN figures are confirmed for the listed locations only. Reported or planned events without reliable exact counts remain blank, and the FY2026 net workforce change is not treated as a layoff count.</div>',unsafe_allow_html=True)

elif page == "Layoff vs Hiring":
    header("March 2026 Oracle workforce reduction", "What Oracle's current US job openings show in the broad areas named in the March 2026 layoff evidence.")
    odf=overlap[overlap["Layoff Event"].eq("ORCL-2026-03-31-WAVE")].copy()
    function_order=["Software Engineering","Cloud / Infrastructure","Consulting","Sales","Cybersecurity"]
    odf["Affected Function"]=pd.Categorical(odf["Affected Function"],categories=function_order,ordered=True)
    odf=odf.sort_values("Affected Function")

    st.markdown("""
    <div class="callout">
      <b>What we compared.</b> Our layoff sources indicate reductions affecting Cloud/Infrastructure,
      Software Engineering, Sales, Consulting, and Cybersecurity in the United States. We then checked
      Oracle's current job openings for those same broad areas.
    </div>
    """,unsafe_allow_html=True)

    metric_cols=st.columns(5)
    for col,(_,row) in zip(metric_cols,odf.iterrows()):
        col.metric(str(row["Affected Function"]),f"{int(row['Current Openings in Broad Area']):,}",help="Current US openings in this broad comparison area")
        col.caption(f"{int(row['Openings Published After Event']):,} published after 31 Mar 2026")

    total_current=int(odf["Current Openings in Broad Area"].sum())
    total_after=int(odf["Openings Published After Event"].sum())
    after_share=total_after/total_current if total_current else 0
    st.markdown(f'<div class="callout"><b>What stands out.</b> {total_after:,} of {total_current:,} current openings in these five broad areas ({after_share:.1%}) were published after the March 2026 event.</div>',unsafe_allow_html=True)

    plot=odf.melt(id_vars=["Affected Function"],value_vars=["Current Openings in Broad Area","Openings Published After Event"],var_name="Measure",value_name="Openings")
    plot["Measure"]=plot["Measure"].replace({"Current Openings in Broad Area":"Current openings","Openings Published After Event":"Published after 31 Mar 2026"})
    fig=px.bar(plot,x="Openings",y="Affected Function",color="Measure",barmode="group",orientation="h",title="Current US openings in March 2026 layoff-affected areas",text="Openings",color_discrete_sequence=[COLORS[1],COLORS[0]])
    fig.update_traces(textposition="outside",cliponaxis=False)
    st.plotly_chart(theme(fig,500),use_container_width=True)

    st.markdown('<div class="callout warning"><b>Interpretation.</b> Oracle continued recruiting in several areas that also appeared in layoff evidence, suggesting selective workforce restructuring rather than a uniform hiring freeze. This does not establish direct replacement of laid-off workers.</div>',unsafe_allow_html=True)
    st.caption("Comparison uses broad job-family, business-unit, country, and publication-date rules from the derived overlap table. Current openings are requisitions in the preserved 17 Aug 2026 snapshot, not completed hires.")




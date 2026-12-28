import hmac
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data_MIMS as data

BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
GENDER_COLORS = {"Female": BLUE, "Male": ORANGE, "Other": AQUA}

st.set_page_config(page_title="Mandya OPD dashboard", page_icon=":material/monitoring:", layout="wide")


# ---------- access ----------
def require_password():
    if st.session_state.get("ok"):
        return
    expected = st.secrets.get("password", "") if hasattr(st, "secrets") else ""
    if not expected:
        st.error("No password is set. Add `password` to the app's secrets.")
        st.stop()
    st.title("Mandya OPD dashboard")
    with st.form("login", width=380):
        entered = st.text_input("Password", type="password")
        if st.form_submit_button("Open dashboard", type="primary"):
            if hmac.compare_digest(entered.encode(), str(expected).encode()):
                st.session_state["ok"] = True
                st.rerun()
            time.sleep(1)  # slows down guessing
            st.error("That password is not right.")
    st.stop()


# ---------- data ----------
@st.cache_resource
def last_good():
    return {}


@st.cache_data(ttl=600, show_spinner="Reading the sheet…")
def fetch(sheet_id):
    table, skipped = data.load_sheet(sheet_id)
    return table, skipped, pd.Timestamp.now(tz="Asia/Kolkata")


def get_data():
    sheet_id = st.secrets.get("sheet_id", "")
    if not sheet_id:
        st.error("No sheet is set. Add `sheet_id` to the app's secrets.")
        st.stop()
    try:
        last_good()["data"] = fetch(sheet_id)
    except (NameError, AttributeError, ImportError):
        raise  # a mistake in the code, not in the sheet
    except Exception as e:  # network, sharing or layout problem
        if "data" not in last_good():
            st.error("The Google Sheet could not be read. Check that link sharing is on "
                     f"(Viewer is enough), then reload. ({type(e).__name__})")
            st.stop()
        st.warning("The Google Sheet could not be reached, so these are the last figures read.")
    return last_good()["data"]


# ---------- charts ----------
def show(fig, height, key):
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=8, b=0), bargap=0.3, showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", dragmode=False)
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def hbar(counts, total, key, empty):
    """Horizontal bars, labelled 'count (share of assessments)'."""
    if counts.empty:
        st.info(empty)
        return
    names = [i if i[:1].isupper() else i[:1].upper() + i[1:] for i in counts["item"]]
    names = ["HIV" if n == "Hiv" else "MRI" if n == "Mri" else n for n in names]
    share = counts["count"] / total
    fig = go.Figure(go.Bar(
        x=counts["count"], y=names, orientation="h", marker=dict(color=BLUE, cornerradius=4),
        text=[f"{c:,} ({s:.0%})" if s >= .01 else f"{c:,} (<1%)" for c, s in zip(counts["count"], share)],
        textposition="outside", cliponaxis=False, customdata=share,
        hovertemplate="<b>%{x:,}</b> assessments (%{customdata:.1%})<br>%{y}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title=None, type="category", automargin=True)
    fig.update_xaxes(visible=False, range=[0, counts["count"].max() * 1.35])
    show(fig, 30 * len(counts) + 24, key)


def columns_chart(labels, values, key, percent_of=None, height=290):
    text = [f"{v / percent_of:.0%}" for v in values] if percent_of else [f"{v:,}" for v in values]
    if len(labels) > 24:
        text = None  # too many bars to label; hover has the value
    fig = go.Figure(go.Bar(x=labels, y=values, marker=dict(color=BLUE, cornerradius=4), text=text,
                           textposition="outside", cliponaxis=False,
                           hovertemplate="<b>%{y:,}</b> assessments<br>%{x}<extra></extra>"))
    fig.update_yaxes(title=None, rangemode="tozero", showticklabels=text is None, showgrid=text is None,
                     range=[0, max(max(values), 1) * 1.15])
    fig.update_xaxes(title=None, type="category", automargin=True)
    if len(labels) > 12:
        fig.update_xaxes(dtick=-(-len(labels) // 8), tickangle=0)
    show(fig, height, key)


def gender_bar(df):
    known = df[df["gender"] != "Not recorded"]
    if known.empty:
        st.info("Gender was not recorded in this period.")
        return
    fig = go.Figure()
    for g, color in GENDER_COLORS.items():
        n = int((known["gender"] == g).sum())
        if n:
            fig.add_bar(x=[n], y=[""], orientation="h", name=g,
                        marker=dict(color=color, line=dict(color="white", width=2)),
                        hovertemplate=f"<b>{n:,}</b> assessments ({n / len(known):.1%})<br>{g}<extra></extra>")
    cols = st.columns(3)
    for c, (g, color) in zip(cols, GENDER_COLORS.items()):
        n = int((known["gender"] == g).sum())
        if n:
            c.markdown(f"<span style='color:{color}'>■</span> {g}", unsafe_allow_html=True)
            c.markdown(f"### {n / len(known):.0%}")
            c.caption(f"{n:,} assessments")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    show(fig, 48, "gender")
    missing = len(df) - len(known)
    if missing:
        st.caption(f"Leaves out {missing:,} with no gender recorded.")


def trend(df, first, last):
    days = (last - first).days + 1
    if days == 1:
        st.subheader("Assessments by hour")
        h = df["hour"].dropna().astype(int)
        if h.empty:
            st.info("No start times were recorded.")
            return
        hours = range(h.min(), h.max() + 1)
        columns_chart([f"{pd.Timestamp(2000, 1, 1, x):%-I %p}" for x in hours],
                      [int((h == x).sum()) for x in hours], "trend")
    elif days <= 45:
        st.subheader("Assessments by day")
        c = df.groupby("date").size().reindex(pd.date_range(first, last), fill_value=0)
        fmt = "%a %-d %b" if days <= 10 else "%-d %b"
        columns_chart([d.strftime(fmt) for d in c.index], c.tolist(), "trend")
    else:
        st.subheader("Assessments by week")
        c = df.groupby(df["date"].dt.to_period("W-SUN").dt.start_time).size()
        c = c.reindex(pd.date_range(c.index.min(), c.index.max(), freq="7D"), fill_value=0)
        columns_chart([d.strftime("%-d %b") for d in c.index], c.tolist(), "trend")
        st.caption("Each bar is one week, named by its Monday.")


# ---------- controls ----------
def label(first, last):
    if first == last:
        return f"{first:%a, %-d %b %Y}"
    return f"{first:%-d %b} to {last:%-d %b %Y}"


def choose_period(df):
    """Returns first day, last day, and the matching earlier period (or None)."""
    lo, hi = df["date"].min(), df["date"].max()
    c1, c2, c3 = st.columns([2.8, 1.4, 1.4], vertical_alignment="bottom")
    kind = c1.segmented_control("Period", ["Day", "Week", "Month", "Custom", "All"],
                                default="Week", required=True, key="kind")
    if kind == "All":
        first, last, before = lo, hi, None
    elif kind == "Month":
        months = sorted(df["date"].dt.to_period("M").unique(), reverse=True)
        m = c2.selectbox("Month", months, format_func=lambda p: p.strftime("%B %Y"))
        first, last = data.period_bounds("Month", m.start_time)
        before = data.period_bounds("Month", first - pd.Timedelta(days=1))
    elif kind == "Custom":
        picked = c2.date_input("From and to", (max(lo, hi - pd.Timedelta(days=13)).date(), hi.date()),
                               min_value=lo.date(), max_value=hi.date(), format="DD/MM/YYYY")
        if len(picked) < 2:
            st.info("Pick the last day of the range as well.")
            st.stop()
        first, last = map(pd.Timestamp, picked)
        n = last - first + pd.Timedelta(days=1)
        before = (first - n, last - n)
    else:
        day = c2.date_input("Day" if kind == "Day" else "Any day in the week", hi.date(),
                            min_value=lo.date(), max_value=hi.date(), format="DD/MM/YYYY")
        first, last = data.period_bounds(kind, day)
        step = pd.Timedelta(days=1 if kind == "Day" else 7)
        before = (first - step, last - step)
    view = c3.selectbox("View", ["Totals", "Assessment list"], key="view")
    if before and before[0] < lo:
        before = None  # not a full earlier period to compare with
    if before and last > hi:  # still running: compare with the same days of the earlier period
        before = (before[0], min(before[1], before[0] + (hi - first)))
    return first, last, before, view


def side_filters(df):
    with st.sidebar:
        st.header("Filters")
        genders = st.multiselect("Gender", ["Female", "Male", "Other", "Not recorded"], placeholder="All")
        ages = st.multiselect("Age group", data.AGE_LABELS, placeholder="All")
        specs = st.multiselect("Specialist", sorted(df["specialist"].unique()), placeholder="All")
        st.header("Charts")
        top = st.selectbox("Items per chart", [10, 20, 50], format_func=lambda n: f"Top {n}")
        merge = st.toggle("Combine body-side variants", True,
                          help="Counts “leg pain (bilateral)” and “leg pain (one leg)” as “leg pain”.")
        st.divider()
        if st.button("Refresh from sheet", icon=":material/refresh:", width="stretch"):
            fetch.clear()
            st.rerun()
    if genders:
        df = df[df["gender"].isin(genders)]
    if ages:
        df = df[df["age_group"].isin(ages)]
    if specs:
        df = df[df["specialist"].isin(specs)]
    return df, top, merge


# ---------- pages ----------
def headline(df, prev, against, merge):
    n = len(df)
    # Days off are skipped: the average is over days that had assessments.
    per_day = n / df["date"].nunique()
    change = f"{n - len(prev):+,} vs {against}" if prev is not None else None
    minutes, seconds = divmod(int(df["seconds"].median()), 60) if df["seconds"].notna().any() else (0, 0)
    # A symptom counts once per assessment, whether chief or associated.
    symptoms = data.count_items(df["chief"] + df["associated"], merge=merge)
    if len(symptoms):
        item, times = symptoms.loc[0, "item"], int(symptoms.loc[0, "count"])
        common, how_often = item[:1].upper() + item[1:], f"{times:,} assessments ({times / n:.0%})"
    else:
        common, how_often = "–", None
    tiles = [
        ("Assessments", f"{n:,}", change, None),
        ("Patients", f"{df['patient'].nunique():,}", None, "Different patient IDs in this period."),
        ("Average per day", f"{per_day:.0f}", None, "Days with no assessments are left out."),
        ("Median age", f"{df['age'].median():.0f}" if df["age"].notna().any() else "–", None, None),
        ("Median assessment time", f"{minutes}m {seconds:02d}s", None, None),
        ("Most common symptom", common, how_often,
         "Mentioned as a chief complaint or an associated symptom. Share of all assessments in the period."),
    ]
    # Long symptom names wrap instead of being cut off.
    st.html("<style>[data-testid='stMetricValue'], [data-testid='stMetricValue'] * "
            "{white-space: normal !important; overflow: visible !important; line-height: 1.15}</style>")
    for start in (0, 3):
        for c, (name, value, delta, tip) in zip(st.columns(3), tiles[start:start + 3]):
            c.metric(name, value, delta, delta_color="off", help=tip, border=True, height="stretch",
                     delta_arrow="off" if name == "Most common symptom" else "auto")


def vitals(df):
    st.subheader("Vitals needing attention")
    bp = df.dropna(subset=["systolic", "diastolic"])
    high = (bp["systolic"] >= 140) | (bp["diastolic"] >= 90)
    known_bp = bp["comorbidities"].map(lambda c: "hypertension" in c)
    spo2, pulse, temp = (df[k].dropna() for k in ("spo2", "pulse", "temperature"))
    tiles = [
        ("BP 140/90 or higher", high, "Either number at or above the limit."),
        ("High BP, no hypertension recorded", high & ~known_bp,
         "A single high reading is not a diagnosis; these may be worth a repeat reading."),
        ("SpO₂ below 94%", spo2 < 94, None),
        ("Pulse over 100", pulse > 100, None),
        ("Temperature 100.4°F or higher", temp >= 100.4, None),
    ]
    for c, (name, hit, tip) in zip(st.columns(5), tiles):
        with c.container(border=True, height="stretch"):
            st.markdown(name, help=tip)
            if len(hit):
                st.markdown(f"### {int(hit.sum()):,}")
                st.caption(f"{hit.mean():.0%} of {len(hit):,} readings")
            else:
                st.caption("No readings")


def totals(df, prev, against, first, last, top, merge):
    n = len(df)
    headline(df, prev, against, merge)

    left, right = st.columns([3, 2], gap="large")
    with left:
        trend(df, first, last)
    with right:
        st.subheader("Gender")
        gender_bar(df)

    st.subheader("Age range")
    ages = df["age_group"].value_counts().reindex(data.AGE_LABELS, fill_value=0)
    if ages.sum():
        columns_chart(data.AGE_LABELS, ages.tolist(), "ages", percent_of=int(ages.sum()), height=250)
        if n - ages.sum():
            st.caption(f"Share of patients with an age recorded; {n - ages.sum():,} had none.")
    else:
        st.info("Age was not recorded in this period.")

    def section(col, title, field, empty, note=None, merged=False):
        with col:
            st.subheader(title)
            counts = data.count_items(df[field], merge=merged)
            hbar(counts.head(top), n, field, empty)
            extra = len(counts) - top
            notes = ([f"{extra} less common not shown."] if extra > 0 else []) + ([note] if note else [])
            if notes:
                st.caption(" ".join(notes))
        return counts

    st.caption("Percentages below are shares of all assessments in the period. "
               "One patient can have several complaints, so they can add up to more than 100%.")
    tables = {}
    a, b = st.columns(2, gap="large")
    tables["Chief complaint"] = section(a, "Common chief complaints", "chief",
                                        "No chief complaints were recorded.", merged=merge)
    tables["Associated symptom"] = section(b, "Associated symptoms", "associated",
                                           "No associated symptoms were recorded.", merged=merge)

    st.subheader("Duration of symptoms")
    groups = df["duration_group"].value_counts().reindex(data.DURATION_LABELS, fill_value=0)
    if groups.sum():
        columns_chart(data.DURATION_LABELS, groups.tolist(), "duration", percent_of=int(groups.sum()), height=270)
        st.caption(f"Share of the {groups.sum():,} assessments ({groups.sum() / n:.0%}) where a duration was "
                   "mentioned. Most are not tied to one symptom in the sheet, so some long ones may describe "
                   "an ongoing illness such as diabetes.")
    else:
        st.info("No durations were mentioned in this period.")

    a, b = st.columns(2, gap="large")
    tables["Comorbidity"] = section(a, "Comorbidities", "comorbidities", "No comorbidities were recorded.")
    with b:
        st.subheader("Specialist recommended")
        spec = df["specialist"].value_counts().rename_axis("item").reset_index(name="count")
        hbar(spec.head(top), n, "specialist", "No specialist was recorded.")
    tables["Specialist"] = spec

    a, b = st.columns(2, gap="large")
    named = df["medications"].map(bool).any()
    unnamed = int((df["unnamed_medicine"] & ~df["medications"].map(bool)).sum())
    if named:  # hidden when nobody named a medicine
        tables["Medication"] = section(
            a, "Medications mentioned", "medications", "",
            f"{unnamed:,} more said they take medicine without naming it." if unnamed else None)
    tables["Past history"] = section(b if named else a, "Past history", "past_history", "No past history was recorded.")

    vitals(df)

    st.subheader("Language spoken")
    lang = df["language"].value_counts()
    st.markdown(" · ".join(f"{k} {v:,} ({v / n:.1%})" for k, v in lang.items()))

    tables["Gender"] = df["gender"].value_counts().rename_axis("item").reset_index(name="count")
    tables["Age group"] = ages.rename_axis("item").reset_index(name="count")
    tables["Duration"] = groups.rename_axis("item").reset_index(name="count")
    out = pd.concat([t.assign(category=k) for k, t in tables.items()])[["category", "item", "count"]]
    st.download_button("Download these totals (CSV)", out.to_csv(index=False).encode("utf-8-sig"),
                       f"mandya_totals_{first:%Y-%m-%d}_{last:%Y-%m-%d}.csv", "text/csv",
                       icon=":material/download:", on_click="ignore")


def assessment_list(df):
    joined = lambda s: s.map(", ".join)
    table = pd.DataFrame({
        "Assessment ID": df["assessment_id"], "Date": df["date"].dt.date, "Age": df["age"],
        "Gender": df["gender"], "Chief complaints": joined(df["chief"]),
        "Associated symptoms": joined(df["associated"]), "Duration": df["duration"].fillna(""),
        "Comorbidities": joined(df["comorbidities"]), "Past history": joined(df["past_history"]),
        "Medications": joined(df["medications"]), "Specialist": df["specialist"]})
    find = st.text_input("Search the list", placeholder="Assessment ID, complaint, specialist…")
    if find:
        text = table.astype(str).agg(" ".join, axis=1).str.lower()
        table = table[text.str.contains(find.lower().strip(), regex=False)]
    st.caption(f"{len(table):,} assessments, newest first")
    st.dataframe(table.iloc[::-1], hide_index=True, width="stretch", height=620,
                 column_config={"Assessment ID": st.column_config.NumberColumn(format="%d", pinned=True),
                                "Date": st.column_config.DateColumn(format="D MMM YYYY"),
                                "Age": st.column_config.NumberColumn(format="%d")})


def main():
    require_password()
    everything, skipped, read_at = get_data()
    st.title("Mandya OPD dashboard")
    first, last, before, view = choose_period(everything)
    filtered, top, merge = side_filters(everything)
    now = filtered[filtered["date"].between(first, last)]
    prev = filtered[filtered["date"].between(*before)] if before else None

    st.markdown(f"**{label(first, last)}**")
    if now.empty:
        st.info("There are no assessments for this selection. Try another date or clear the filters.")
    elif view == "Totals":
        totals(now, prev, label(*before) if before else None, first, last, top, merge)
    else:
        assessment_list(now)

    st.caption(f"Sheet read {read_at:%-d %b %Y, %-I:%M %p} IST; checked again every 10 minutes. "
               "Complaints, symptoms and specialists are the assessment system's output, "
               "not a doctor's diagnosis."
               + (f" Tabs skipped because their columns differ: {', '.join(skipped)}." if skipped else ""))


main()

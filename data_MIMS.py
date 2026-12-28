"""Load the Mandya reports sheet and turn it into clean, countable columns.

No Streamlit in here, so everything can be tested on its own.
Names, phone numbers, addresses and conversations are never kept.
"""
import io
import json
import re

import pandas as pd
import requests

NO_SPECIALIST = "Not recorded"
REQUIRED = {"assessment_id", "Date", "complete_report", "specialist", "Chief complaints"}

# Different spellings of the same department in the sheet.
SPECIALISTS = {
    "general practitioner": "General Physician",
    "general physician": "General Physician",
    "internal medicine": "General Physician",
    "general surgery": "General Surgeon",
    "opthalmology": "Ophthalmologist",
    "ophthalmology": "Ophthalmologist",
    "orthopedics": "Orthopedic Specialist",
    "e.n.t": "ENT Specialist",
    "e n t specialist": "ENT Specialist",
    "ent": "ENT Specialist",
    "ctvs": "Cardiothoracic Surgeon (CTVS)",
}
LANGUAGES = {"kn": "Kannada", "hi": "Hindi", "en": "English", "te": "Telugu",
             "ta": "Tamil", "ml": "Malayalam", "mr": "Marathi", "ur": "Urdu"}

AGE_BINS = [0, 18, 30, 40, 50, 60, 70, 80, 200]
AGE_LABELS = ["Under 18", "18–29", "30–39", "40–49", "50–59", "60–69", "70–79", "80 and over"]

DURATION_BINS = [-1, 1, 3, 7, 29, 183, 366, 1830, 10**6]
DURATION_LABELS = ["Up to 1 day", "2–3 days", "4–7 days", "8–29 days",
                   "1–6 months", "7–12 months", "Over 1–5 years", "Over 5 years"]

# Readings outside these ranges are treated as typing or device errors.
PLAUSIBLE = {"systolic": (50, 260), "diastolic": (30, 160), "pulse": (25, 220),
             "spo2": (50, 100), "temperature": (90, 110)}

_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_WORDS.update({"a": 1, "an": 1, "couple": 2, "few": 3, "thirty": 30, "forty": 40, "fifty": 50})
_UNIT_DAYS = {"minute": 0, "hour": 1 / 24, "day": 1, "night": 1, "week": 7, "month": 30.44, "year": 365.25}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(sorted(_WORDS, key=len, reverse=True)) + ")"
_DURATION = re.compile(
    rf"\b{_NUM}(?:\s*(?:or|to|-|–)\s*{_NUM})?\s*(?:of\s+)?(minute|hour|day|night|week|month|year)s?\b")


def duration_days(text):
    """'two or three years' -> 913.1; None when no length can be read from it."""
    t = str(text).lower().strip()
    m = _DURATION.search(t)
    if m:
        nums = [float(_WORDS.get(n, n)) for n in m.group(1, 2) if n]
        return sum(nums) / len(nums) * _UNIT_DAYS[m.group(3)]
    if re.search(r"\b(today|morning|yesterday|last night|tonight)\b", t):
        return 1.0
    return None


def split_items(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    items = [i.strip().lower() for i in str(value).split(",")]
    return list(dict.fromkeys(i for i in items if i and i not in {"nan", "none"}))


def merge_variants(items):
    """'leg pain (bilateral)' and 'leg pain' count as one complaint, once per patient."""
    return list(dict.fromkeys(re.sub(r"\s*\(.*?\)", "", i).strip() for i in items))


def clean_specialist(value):
    v = "" if pd.isna(value) else str(value).strip()
    return SPECIALISTS.get(v.lower(), v) or NO_SPECIALIST


def _report_fields(raw):
    """The few fields only the JSON report has: start time, patient key, durations."""
    try:
        j = json.loads(raw)
        f = j.get("final_report") or {}
        info = f.get("additional_info") or {}
        linked = list((f.get("symptom_duration") or {}).values())
        linked += [c.get("duration") for c in f.get("chief_complaints") or [] if c.get("duration")]
        spoken = [str(d) for d in linked + list(info.get("duration_other") or [])]
        return {"start": j.get("assessment_starttimestamp"), "patient": j.get("user_id"),
                "spoken": spoken, "unnamed_medicine": bool(info.get("medication_mentioned_generic"))}
    except (TypeError, ValueError, AttributeError):
        return {"start": None, "patient": None, "spoken": [], "unnamed_medicine": False}


def _seconds(value):
    m = re.match(r"(?:(\d+)h\s*)?(\d+)m\s*(\d+)s", str(value))
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


def _vitals(df):
    text = df["vitals"].fillna("").astype(str) if "vitals" in df else pd.Series("", index=df.index)
    patterns = {"systolic": r"bp\s*=\s*(\d+)\s*/", "diastolic": r"bp\s*=\s*\d+\s*/\s*(\d+)",
                "pulse": r"pulse\s*=\s*([\d.]+)", "spo2": r"spo2\s*=\s*([\d.]+)",
                "temperature": r"temperature\s*=\s*([\d.]+)"}
    out = pd.DataFrame({k: pd.to_numeric(text.str.extract(p)[0], errors="coerce")
                        for k, p in patterns.items()})
    for k, (lo, hi) in PLAUSIBLE.items():
        out[k] = out[k].where(out[k].between(lo, hi))
    return out


def clean(raw):
    """Raw rows from all tabs -> one tidy row per assessment."""
    raw = raw.drop_duplicates("assessment_id").reset_index(drop=True)
    rep = pd.DataFrame([_report_fields(r) for r in raw["complete_report"]], index=raw.index)

    start = rep["start"].astype("string").str.replace(r"\s*[AP]M$", "", regex=True)
    start = pd.to_datetime(start, errors="coerce", format="%Y-%m-%d %H:%M:%S")
    # Tab dates have no year ("Oct 7"); used only if the report has no timestamp.
    year = int(start.dt.year.mode().iloc[0]) if start.notna().any() else pd.Timestamp.now().year
    fallback = pd.to_datetime(raw["Date"].astype(str) + f" {year}", errors="coerce", format="%b %d %Y")

    def col(name):
        return raw[name] if name in raw else pd.Series(None, index=raw.index, dtype="object")

    df = pd.DataFrame({
        "assessment_id": raw["assessment_id"],
        "date": start.fillna(fallback).dt.normalize(),
        "hour": start.dt.hour,
        "patient": rep["patient"],
        "age": pd.to_numeric(col("age"), errors="coerce"),
        "gender": col("gender").map({"M": "Male", "F": "Female", "O": "Other"}).astype("object").fillna("Not recorded"),
        "language": col("Language").map(lambda v: LANGUAGES.get(v, v)).astype("object").fillna("Not recorded"),
        "specialist": col("specialist").map(clean_specialist),
        "chief": col("Chief complaints").map(split_items),
        "associated": col("Associated symptoms").map(split_items),
        "past_history": col("past_history").map(split_items),
        "comorbidities": col("comorbidities").map(split_items),
        "medications": col("medications").map(split_items),
        "unnamed_medicine": rep["unnamed_medicine"],
        "seconds": col("assessment_duration").map(_seconds).astype("float"),
    })
    df["age_group"] = pd.cut(df["age"], AGE_BINS, right=False, labels=AGE_LABELS)

    spoken, days = [], []
    for texts, age in zip(rep["spoken"], df["age"]):
        found = [(t, duration_days(t)) for t in texts]
        # Longer than the patient has lived means it was misheard.
        found = [(t, d) for t, d in found if d is not None and not (d / 365.25 > age)]
        spoken.append(found[0][0] if found else None)
        days.append(found[0][1] if found else None)
    df["duration"] = spoken
    df["duration_days"] = pd.Series(days, index=df.index, dtype="float")
    df["duration_group"] = pd.cut(df["duration_days"].round(), DURATION_BINS, labels=DURATION_LABELS)

    df = pd.concat([df, _vitals(raw)], axis=1)
    return df.dropna(subset=["date"]).sort_values(["date", "assessment_id"]).reset_index(drop=True)


def load_sheet(sheet_id):
    """Download every tab. Returns (clean table, names of tabs that were skipped)."""
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    if not r.content.startswith(b"PK"):  # a sign-in page instead of a workbook
        raise PermissionError("Google returned a sign-in page")
    return parse_workbook(r.content)


def parse_workbook(content):
    good, skipped = [], []
    for name, tab in pd.read_excel(io.BytesIO(content), sheet_name=None).items():
        tab = tab.dropna(subset=["assessment_id"]) if REQUIRED <= set(tab.columns) else None
        if tab is None:
            skipped.append(name)
        elif len(tab):
            good.append(tab)
    if not good:
        raise ValueError("No tab has the expected columns")
    return clean(pd.concat(good, ignore_index=True)), skipped


def period_bounds(kind, day):
    """First and last day of the day / week (Mon–Sun) / month containing `day`."""
    day = pd.Timestamp(day).normalize()
    if kind == "Day":
        return day, day
    if kind == "Week":
        first = day - pd.Timedelta(days=day.weekday())
        return first, first + pd.Timedelta(days=6)
    first = day.replace(day=1)
    return first, first + pd.offsets.MonthEnd(0)


def count_items(lists, merge=True):
    """Number of assessments mentioning each item, most common first."""
    lists = lists.map(merge_variants) if merge else lists
    s = lists.explode().dropna()
    c = s.value_counts().rename_axis("item").reset_index(name="count")
    return c.sort_values(["count", "item"], ascending=[False, True], ignore_index=True)

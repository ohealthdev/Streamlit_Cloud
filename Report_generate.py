import streamlit as st
import requests
import json
import time
from datetime import datetime
import pandas as pd
import html as _html

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
BASE_URL = "https://prod.o-health.in/api/v2"
AUTH = {"user_name": "s.h", "password": "18581"}

REPORT_FIELDS = [
    "specialist",
    "symptom_duration",
    "symptoms",
    "initial_symptom",
    "past_history",
    "symptoms_SLM",
    "past_history_SLM",
]

st.set_page_config(
    page_title="O-Health API Automator",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# CUSTOM CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --bg: #0d1117;
    --surface: #161b22;
    --surface2: #1c2333;
    --border: #30363d;
    --accent: #2ea4ff;
    --accent2: #3dd68c;
    --warn: #f0883e;
    --danger: #f85149;
    --text: #e6edf3;
    --text2: #8b949e;
    --text3: #6e7681;
}

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    background-color: var(--bg);
    color: var(--text);
}

.stApp { background-color: var(--bg); }

/* ── Header ── */
.app-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 20px 0 28px 0;
    border-bottom: 1px solid var(--border);
    margin-bottom: 24px;
}
.app-header .logo {
    width: 40px; height: 40px;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 20px;
}
.app-header h1 {
    margin: 0; font-size: 1.4rem; font-weight: 600; color: var(--text);
    letter-spacing: -0.02em;
}
.app-header p { margin: 0; font-size: 0.8rem; color: var(--text2); }

/* ── Section labels ── */
.section-label {
    font-size: 0.7rem; font-weight: 600; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--text3);
    margin-bottom: 8px;
}

/* ── Step chip ── */
.step-chip {
    display: inline-flex; align-items: center; gap: 8px;
    background: var(--surface2); border: 1px solid var(--border);
    border-radius: 20px; padding: 6px 14px;
    font-size: 0.78rem; color: var(--text2); margin-bottom: 12px;
}
.step-chip .dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--accent2);
}
.step-chip.running .dot { background: var(--warn); animation: pulse 1s infinite; }
.step-chip.done .dot { background: var(--accent2); }
.step-chip.error .dot { background: var(--danger); }
@keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:0.4; } }

/* ── Field card ── */
.field-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 10px;
}
.field-card .field-name {
    font-size: 0.72rem; font-weight: 600; color: var(--accent);
    text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 6px;
}
.field-card .field-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem; color: var(--text);
    line-height: 1.5;
}

/* ── Conversation turn ── */
.conv-turn {
    display: flex; gap: 10px; margin-bottom: 14px;
    align-items: flex-start;
}
.conv-turn .avatar {
    min-width: 28px; height: 28px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 700;
    flex-shrink: 0;
}
.conv-turn.patient .avatar { background: #21262d; color: var(--text2); }
.conv-turn.ai .avatar { background: linear-gradient(135deg,var(--accent),var(--accent2)); color: #fff; }
.conv-turn .bubble {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 14px;
    font-size: 0.83rem; line-height: 1.5; color: var(--text); flex: 1;
}
.conv-turn.ai .bubble { border-color: #1d3a5f; background: #0d1f33; }
.conv-turn .cat-badge {
    font-size: 0.68rem; color: var(--text3); margin-bottom: 4px;
    font-weight: 500;
}

/* ── Diff table ── */
.diff-match { color: var(--accent2); }
.diff-change { color: var(--warn); font-weight: 600; }

/* ── Progress log ── */
.log-line {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem; color: var(--text2);
    padding: 3px 0;
    border-bottom: 1px solid #1c1c1c;
}
.log-line.ok { color: var(--accent2); }
.log-line.err { color: var(--danger); }
.log-line.info { color: var(--accent); }

/* ── JSON viewer ── */
.json-block {
    background: #0a0e13;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    color: #adbac7;
    overflow-x: auto;
    line-height: 1.6;
    max-height: 420px;
    overflow-y: auto;
}

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] .stMarkdown { color: var(--text2); }

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, #1a6faa, #0d5490) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 10px 24px !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.01em !important;
    transition: opacity 0.15s !important;
}
.stButton > button:hover { opacity: 0.88 !important; }

/* ── Input ── */
.stNumberInput input, .stTextInput input {
    background: var(--surface2) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    color: var(--text) !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: var(--surface) !important;
    border-bottom: 1px solid var(--border) !important;
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    border-radius: 6px 6px 0 0 !important;
    color: var(--text2) !important;
    font-size: 0.82rem !important;
    padding: 8px 16px !important;
}
.stTabs [aria-selected="true"] {
    background: var(--surface2) !important;
    color: var(--accent) !important;
    border-bottom: 2px solid var(--accent) !important;
}

/* expanders */
details { border: 1px solid var(--border) !important; border-radius: 8px !important; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# API HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def fetch_report(assessment_id: int) -> dict:
    payload = {"assessment_id": assessment_id, **AUTH}
    r = requests.post(
        f"{BASE_URL}/temp/admin/getCompleteReportDirect",
        json=payload, timeout=30
    )
    r.raise_for_status()
    return r.json()


def start_primary_conversation(transcription: str) -> dict:
    r = requests.post(
        f"{BASE_URL}/assessment/primaryConversationWrapper",
        json={"transcription": transcription}, timeout=30
    )
    r.raise_for_status()
    return r.json()


def send_followup(assessment_id: int, transcription: str) -> dict:
    r = requests.post(
        f"{BASE_URL}/assessment/followupConversationWrapper",
        json={"assessment_id": assessment_id, "transcription": transcription},
        timeout=30
    )
    r.raise_for_status()
    return r.json()


def extract_fields(report: dict) -> dict:
    fr = report.get("final_report", report)
    return {f: fr.get(f) for f in REPORT_FIELDS}


def is_session_end(response: dict) -> bool:
    return "token_number" in response or "doctor_name" in response


# ─────────────────────────────────────────────────────────────────────────────
# RENDER HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def field_card(name: str, value):
    if value is None:
        disp = "<span style='color:#6e7681'>—</span>"
    elif isinstance(value, (dict, list)):
        disp = f"<pre style='margin:0'>{json.dumps(value, indent=2)}</pre>"
    else:
        disp = str(value)
    st.markdown(f"""
    <div class="field-card">
        <div class="field-name">{name}</div>
        <div class="field-val">{disp}</div>
    </div>
    """, unsafe_allow_html=True)


def render_old_fields(fields: dict, label="OLD REPORT FIELDS"):
    st.markdown(f'<div class="section-label">{label}</div>', unsafe_allow_html=True)
    for k, v in fields.items():
        field_card(k, v)


def render_conversation(conv_history: list):
    if not conv_history:
        st.info("No conversation history available.")
        return
    for i, turn in enumerate(conv_history):
        if "user" in turn:
            st.markdown(f"""
            <div class="conv-turn patient">
                <div class="avatar">P</div>
                <div class="bubble">
                    <div class="cat-badge">Initial complaint</div>
                    {turn['user']}
                </div>
            </div>""", unsafe_allow_html=True)
        elif "followup_question_en" in turn:
            st.markdown(f"""
            <div class="conv-turn ai">
                <div class="avatar">AI</div>
                <div class="bubble">
                    <div class="cat-badge">{turn.get('category') or ''}</div>
                    <strong>{turn['followup_question_en']}</strong>
                </div>
            </div>""", unsafe_allow_html=True)
            if turn.get("response"):
                st.markdown(f"""
                <div class="conv-turn patient">
                    <div class="avatar">P</div>
                    <div class="bubble">{turn['response']}</div>
                </div>""", unsafe_allow_html=True)


def render_json_block(data: dict):
    pretty = _html.escape(json.dumps(data, indent=2, ensure_ascii=False))
    st.markdown(f'<div class="json-block"><pre style="margin:0">{pretty}</pre></div>',
                unsafe_allow_html=True)


def compare_fields(old: dict, new: dict):
    rows = []
    for k in REPORT_FIELDS:
        ov = old.get(k)
        nv = new.get(k)
        changed = ov != nv
        rows.append({"Field": k,
                     "Old Value": json.dumps(ov) if isinstance(ov,(dict,list)) else str(ov),
                     "New Value": json.dumps(nv) if isinstance(nv,(dict,list)) else str(nv),
                     "Changed": "✅ Same" if not changed else "🔄 Changed"})
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# CLINICAL SUMMARY (OLD vs NEW) HELPERS
# ─────────────────────────────────────────────────────────────────────────────

# Candidate JSON keys per UI field (first match wins, shallowest level first).
# If your API uses a different key name, just add it to the list.
KEY_CANDIDATES = {
    "initial_symptom": ["initial_symptom", "chief_complaint"],
    "symptoms":        ["symptoms"],
    "duration":        ["symptom_duration", "duration"],
    "medication":      ["medication", "medications", "current_medication",
                        "current_medications", "medication_history"],
    "lifestyle":       ["lifestyle_factors", "lifestyle_factor", "lifestyle"],
    "comorbidities":   ["comorbidities", "comorbidity", "co_morbidities"],
    "specialist":      ["specialist", "specialist_recommended"],
}

# (ui_key, label shown in UI, source description)
SUMMARY_ROWS = [
    ("initial_symptom", "Chief Complaint",       "initial_symptom"),
    ("associated",      "Associated Symptoms",   "symptoms − initial_symptom"),
    ("duration",        "Duration",              "symptom_duration"),
    ("medication",      "Medication",            "medication"),
    ("lifestyle",       "Summary",               "lifestyle_factors"),
    ("comorbidities",   "Comorbidities",         "comorbidities"),
    ("specialist",      "Specialist",            "specialist"),
]

_SKIP_KEYS = {"conversation_history"}


def _is_empty(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _bfs_find(root, candidates, prefix):
    """Breadth-first search through nested dicts (shallowest hit wins).
    Returns (value, path) or (None, None). Non-empty values are preferred;
    an empty-but-present key is returned only if nothing better exists."""
    queue = [(root, prefix)]
    empty_hit = (None, None)
    while queue:
        node, path = queue.pop(0)
        if not isinstance(node, dict):
            continue
        for c in candidates:
            if c in node:
                if not _is_empty(node[c]):
                    return node[c], f"{path}.{c}"
                if empty_hit[1] is None:
                    empty_hit = (node[c], f"{path}.{c}")
        for k, v in node.items():
            if k not in _SKIP_KEYS and isinstance(v, dict):
                queue.append((v, f"{path}.{k}"))
    return empty_hit


def find_key(report: dict, candidates):
    fr = report.get("final_report", report) if isinstance(report, dict) else {}
    val, path = _bfs_find(fr, candidates, "final_report")
    if path is None:                       # fall back to top-level of the response
        val, path = _bfs_find(report, candidates, "root")
    return val, path


def to_list(v):
    if _is_empty(v):
        return []
    if isinstance(v, dict):
        return [str(k) for k in v.keys()]
    if isinstance(v, (list, tuple, set)):
        return [str(x).strip() for x in v if str(x).strip()]
    return [s.strip() for s in str(v).split(",") if s.strip()]


def extract_summary(report: dict) -> dict:
    """Return {ui_key: (value, source_path)} for the 7 clinical-summary fields."""
    out = {}
    for ui_key, cands in KEY_CANDIDATES.items():
        out[ui_key] = find_key(report, cands)

    # associated symptoms = symptoms − initial_symptom (case-insensitive)
    syms = to_list(out["symptoms"][0])
    init = to_list(out["initial_symptom"][0])
    init_l = {s.lower() for s in init}
    assoc = [s for s in syms if s.lower() not in init_l]
    out["associated"] = (assoc, "symptoms − initial_symptom")
    return out


POLL_ATTEMPTS = 8       # how many times to re-fetch the new report
POLL_DELAY_S = 4        # seconds between attempts (report is generated async)
REQUIRED_FOR_READY = [("symptoms", "symptoms"), ("lifestyle", "lifestyle_factors")]


HISTORY_Q = "Do you have any history of any illness?"
HISTORY_ANSWER = "n/a"


def _is_history_q(q: str) -> bool:
    return "history of any illness" in (q or "").lower()


def inject_history_turn(report: dict) -> dict:
    """The front end asks the history question itself, so the server never records it.
    Insert it (answer 'n/a') right after the initial complaint, same shape as the old report."""
    import copy
    rep = copy.deepcopy(report)
    fr = rep.get("final_report", rep)
    hist = fr.get("conversation_history")
    if not isinstance(hist, list) or any(_is_history_q(t.get("followup_question_en", "")) for t in hist if isinstance(t, dict)):
        return rep
    pos = next((i + 1 for i, t in enumerate(hist) if isinstance(t, dict) and "user" in t), 0)
    hist.insert(pos, {
        "category": None, "risk_factor": False,
        "followup_question_en": HISTORY_Q, "response": HISTORY_ANSWER, "response_hi": "",
    })
    return rep


def report_is_ready(report: dict):
    """A report counts as complete once symptoms and lifestyle_factors are populated."""
    missing = [name for ui_key, name in REQUIRED_FOR_READY
               if _is_empty(find_key(report, KEY_CANDIDATES[ui_key])[0])]
    return (not missing), missing


def _norm(v):
    if _is_empty(v):
        return ""
    if isinstance(v, list):
        return json.dumps(sorted(str(x).strip().lower() for x in v))
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True).lower()
    return str(v).strip().lower()


def _render_value_html(v) -> str:
    esc = _html.escape
    if _is_empty(v):
        return "<span style='color:#6e7681'>—</span>"
    if isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v):
        return "".join(
            f"<span style='display:inline-block;background:#21262d;border:1px solid #30363d;"
            f"border-radius:14px;padding:2px 10px;margin:2px 4px 2px 0;font-size:0.78rem'>{esc(str(x))}</span>"
            for x in v
        )
    if isinstance(v, dict) and all(not isinstance(x, (dict, list)) for x in v.values()):
        return "".join(
            f"<div><span style='color:#8b949e'>{esc(str(k))}:</span> {esc(str(x))}</div>"
            for k, x in v.items()
        )
    if isinstance(v, (dict, list)):
        return f"<pre style='margin:0;white-space:pre-wrap;font-size:0.75rem'>{esc(json.dumps(v, indent=2, ensure_ascii=False))}</pre>"
    return esc(str(v))


def render_comparison_grid(old_report: dict, new_report):
    old_s = extract_summary(old_report)
    new_s = extract_summary(new_report) if new_report else None

    # ── build row data
    rows, changed_n, same_n = [], 0, 0
    for ui_key, label, src in SUMMARY_ROWS:
        ov, op = old_s[ui_key]
        nv, np_ = (new_s[ui_key] if new_s else (None, None))
        if new_s is None:
            status = "pending"
        elif _norm(ov) == _norm(nv):
            status = "same"; same_n += 1
        else:
            status = "changed"; changed_n += 1
        rows.append((label, src, ov, op, nv, np_, status))

    # ── header + metrics
    st.markdown(
        "<div style='display:flex;align-items:center;gap:14px;margin:4px 0 14px 0'>"
        "<span style='font-size:1rem;font-weight:700;color:#e6edf3'>Clinical Summary — Old vs New</span>"
        "<span style='font-size:0.72rem;color:#6e7681'>"
        f"{same_n} same · {changed_n} changed"
        f"{'' if new_s else ' · new report pending'}</span></div>",
        unsafe_allow_html=True,
    )

    # ── column headers
    grid = "display:grid;grid-template-columns:150px 1fr 1fr 96px;gap:12px;align-items:stretch;"
    st.markdown(
        f"<div style='{grid}margin-bottom:6px'>"
        "<div></div>"
        "<div style='font-size:0.7rem;font-weight:700;letter-spacing:0.08em;color:#2ea4ff'>"
        "● OLD &nbsp;<span style='color:#6e7681;font-weight:500'>original report</span></div>"
        "<div style='font-size:0.7rem;font-weight:700;letter-spacing:0.08em;color:#3dd68c'>"
        "● NEW &nbsp;<span style='color:#6e7681;font-weight:500'>replayed report</span></div>"
        "<div></div></div>",
        unsafe_allow_html=True,
    )

    # ── rows
    esc = _html.escape
    badge_cfg = {
        "same":    ("✅ Same",    "#3dd68c", "#0d1a0d"),
        "changed": ("🔄 Changed", "#f0883e", "#1a1200"),
        "pending": ("⏳ Pending", "#6e7681", "#161b22"),
    }
    html_rows = []
    for label, src, ov, op, nv, np_, status in rows:
        btxt, bcol, bbg = badge_cfg[status]
        new_border = "#f0883e" if status == "changed" else "#3dd68c"
        old_src = f"<div style='font-size:0.62rem;color:#484f58;margin-top:6px'>{esc(op or 'key not found')}</div>"
        new_src = (f"<div style='font-size:0.62rem;color:#484f58;margin-top:6px'>{esc(np_ or 'key not found')}</div>"
                   if new_s else "")
        new_body = _render_value_html(nv) if new_s else "<span style='color:#6e7681'>waiting for run…</span>"
        html_rows.append(
            f"<div style='{grid}margin-bottom:10px'>"
            f"<div style='padding-top:10px'><div style='font-size:0.78rem;font-weight:600;color:#e6edf3'>{esc(label)}</div>"
            f"<div style='font-size:0.62rem;color:#6e7681;margin-top:2px'>{esc(src)}</div></div>"
            f"<div style='background:#0d1f33;border:1px solid #1d3a5f;border-left:4px solid #2ea4ff;"
            f"border-radius:8px;padding:10px 14px;font-size:0.84rem;color:#e6edf3;line-height:1.5'>"
            f"{_render_value_html(ov)}{old_src}</div>"
            f"<div style='background:#0d1a12;border:1px solid #1a3a2a;border-left:4px solid {new_border};"
            f"border-radius:8px;padding:10px 14px;font-size:0.84rem;color:#e6edf3;line-height:1.5'>"
            f"{new_body}{new_src}</div>"
            f"<div style='padding-top:10px'><span style='font-size:0.7rem;font-weight:600;color:{bcol};"
            f"background:{bbg};padding:3px 10px;border-radius:20px;white-space:nowrap'>{btxt}</span></div>"
            "</div>"
        )
    st.markdown("".join(html_rows), unsafe_allow_html=True)

    # ── debug helper: which keys did the API actually return?
    with st.expander("🔍 Debug: keys detected in each report", expanded=False):
        def _keys(rep):
            fr = rep.get("final_report", rep) if isinstance(rep, dict) else {}
            return sorted(fr.keys()) if isinstance(fr, dict) else []
        dc1, dc2 = st.columns(2)
        with dc1:
            st.caption("OLD report — final_report keys")
            st.code(", ".join(_keys(old_report)) or "—")
        with dc2:
            st.caption("NEW report — final_report keys")
            st.code(", ".join(_keys(new_report)) if new_report else "—")
        st.caption("If a field shows 'key not found', add the real key name to KEY_CANDIDATES in the code.")


PALETTE = {
    "old": ("#2ea4ff", "#0d1f33", "#1d3a5f", "OLD", "original report"),
    "new": ("#3dd68c", "#0d1a12", "#1a3a2a", "NEW", "replayed report"),
}
OTHER_FIELDS = [("symptoms", ["symptoms"]), ("symptoms_SLM", ["symptoms_SLM"]),
                ("past_history", ["past_history"]), ("past_history_SLM", ["past_history_SLM"])]


def render_report_cards(report: dict, side: str):
    """One report (old or new) as a clean card list, colour-coded by side."""
    acc, bg, bd, tag, sub = PALETTE[side]
    esc = _html.escape
    meta = [("Assessment ID", report.get("assessment_id")), ("Doctor", report.get("doctor_name")),
            ("Token", report.get("token_number")), ("Started", report.get("assessment_starttimestamp")),
            ("Ended", report.get("assessment_endtimestamp"))]
    chips = "".join(
        f"<span style='margin-right:18px;font-size:0.72rem;color:#8b949e'>{esc(k)}: "
        f"<span style='color:#e6edf3;font-family:JetBrains Mono,monospace'>{esc(str(v))}</span></span>"
        for k, v in meta if v not in (None, ""))
    st.markdown(
        f"<div style='background:{bg};border:1px solid {bd};border-left:5px solid {acc};border-radius:10px;"
        f"padding:12px 16px;margin-bottom:14px'><div style='font-size:0.8rem;font-weight:700;color:{acc};"
        f"letter-spacing:0.08em'>● {tag} <span style='color:#6e7681;font-weight:500'>{sub}</span></div>"
        f"<div style='margin-top:6px'>{chips}</div></div>", unsafe_allow_html=True)

    summ = extract_summary(report)
    out = []
    for ui_key, label, src in SUMMARY_ROWS:
        val, path = summ[ui_key]
        out.append(
            f"<div style='background:{bg};border:1px solid {bd};border-left:4px solid {acc};border-radius:8px;"
            f"padding:10px 14px;margin-bottom:10px'>"
            f"<div style='display:flex;justify-content:space-between;align-items:baseline'>"
            f"<span style='font-size:0.72rem;font-weight:700;color:{acc};text-transform:uppercase;"
            f"letter-spacing:0.06em'>{esc(label)}</span>"
            f"<span style='font-size:0.62rem;color:#484f58'>{esc(path or 'key not found')}</span></div>"
            f"<div style='margin-top:6px;font-size:0.86rem;line-height:1.55;color:#e6edf3'>{_render_value_html(val)}</div></div>")
    st.markdown("".join(out), unsafe_allow_html=True)

    with st.expander("Other fields (symptoms, SLM, past history)"):
        rows = []
        for name, cands in OTHER_FIELDS:
            val, path = find_key(report, cands)
            rows.append(
                f"<div style='border-bottom:1px solid #21262d;padding:8px 0'>"
                f"<div style='font-size:0.7rem;font-weight:600;color:{acc}'>{esc(name)}</div>"
                f"<div style='font-size:0.82rem;color:#e6edf3'>{_render_value_html(val)}</div></div>")
        st.markdown("".join(rows), unsafe_allow_html=True)


def render_replay_log():
    turns = st.session_state.replay_turns
    if not turns:
        st.info("Replay not yet completed.")
        return
    esc = _html.escape
    for t in turns:
        ended = t.get("session_end", False)
        app_side = t.get("turn") == 0
        border = "#1a3a1a" if ended else ("#3a2a00" if app_side else "#30363d")
        st.markdown(
            f"<div style='background:#161b22;border:1px solid {border};border-radius:10px;padding:12px 16px;margin-bottom:10px'>"
            f"<div style='display:flex;gap:10px;margin-bottom:8px'>"
            f"<span style='font-size:0.7rem;font-weight:700;color:#6e7681'>{'APP-SIDE' if app_side else 'TURN ' + str(t['turn'])}</span>"
            f"<span style='font-size:0.7rem;color:#2ea4ff'>{esc(str(t.get('question_category') or ''))}</span>"
            f"{'<span style=font-size:0.7rem;color:#3dd68c;margin-left:auto>SESSION END</span>' if ended else ''}</div>"
            f"<div style='font-size:0.82rem;color:#8b949e;margin-bottom:6px'>❓ {esc(str(t['question_en']))}</div>"
            f"<div style='font-size:0.82rem;color:#e6edf3'>💬 {esc(str(t['answer_sent']))}</div>"
            f"<div style='font-size:0.68rem;color:#6e7681;margin-top:4px'>{esc(str(t.get('how','')))}</div></div>",
            unsafe_allow_html=True)
    ser = st.session_state.session_end_response
    if ser:
        st.markdown(
            "<div style='background:#0d1f0d;border:1px solid #2ea44f;border-radius:10px;padding:16px;margin-top:8px'>"
            "<div style='font-size:0.75rem;font-weight:600;color:#3dd68c;margin-bottom:10px'>🏁 SESSION SUMMARY</div>"
            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:0.85rem;color:#e6edf3'>"
            f"<div><div style='font-size:0.7rem;color:#6e7681'>Doctor</div>{_html.escape(str(ser.get('doctor_name','—')))}</div>"
            f"<div><div style='font-size:0.7rem;color:#6e7681'>Department</div>{_html.escape(str(ser.get('doctor_department','—')))}</div>"
            f"<div><div style='font-size:0.7rem;color:#6e7681'>Recommended Specialist</div>{_html.escape(str(ser.get('specialist_recommended','—')))}</div>"
            f"<div><div style='font-size:0.7rem;color:#6e7681'>Token #</div>{_html.escape(str(ser.get('token_number','—')))}</div>"
            "</div></div>", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# SESSION STATE INIT
# ─────────────────────────────────────────────────────────────────────────────

def init_state():
    defaults = {
        "step": 0,
        "logs": [],
        "old_report": None,
        "old_fields": None,
        "new_report": None,
        "new_fields": None,
        "conv_history": [],
        "new_assessment_id": None,
        "replay_turns": [],
        "session_end_response": None,
        "running": False,
        "error": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ─────────────────────────────────────────────────────────────────────────────
# LOG HELPER
# ─────────────────────────────────────────────────────────────────────────────

def log(msg: str, level: str = "info"):
    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.logs.append({"ts": ts, "msg": msg, "level": level})


# ─────────────────────────────────────────────────────────────────────────────
# AUTOMATION CORE
# ─────────────────────────────────────────────────────────────────────────────

def run_automation(assessment_id: int, log_placeholder, status_placeholder):

    def update_status(msg, level="info"):
        log(msg, level)
        with log_placeholder:
            render_live_log()

    def render_live_log():
        lines = "".join(
            f'<div class="log-line {e["level"]}">[{e["ts"]}] {e["msg"]}</div>'
            for e in st.session_state.logs[-30:]
        )
        st.markdown(f'<div style="max-height:280px;overflow-y:auto;background:#0a0e13;border:1px solid #30363d;border-radius:8px;padding:12px">{lines}</div>',
                    unsafe_allow_html=True)

    try:
        # ── STEP 1: Fetch old report ──────────────────────────────────────
        update_status(f"📥 Fetching report for assessment_id={assessment_id}...")
        old_report = fetch_report(assessment_id)
        st.session_state.old_report = old_report
        st.session_state.old_fields = extract_fields(old_report)
        fr = old_report.get("final_report", old_report)
        conv_history = fr.get("conversation_history", [])
        st.session_state.conv_history = conv_history
        update_status(f"✅ Report fetched. {len(conv_history)} conversation turns found.", "ok")
        st.session_state.step = 1

        # ── STEP 2: Extract first user message ───────────────────────────
        first_msg = None
        for turn in conv_history:
            if "user" in turn and turn["user"]:
                first_msg = turn["user"]
                break

        if not first_msg:
            update_status("❌ No initial user message found in conversation history.", "err")
            st.session_state.error = "No initial user message found."
            return

        update_status(f"💬 Initial complaint: \"{first_msg[:80]}...\"")

        # ── STEP 3: Primary conversation ─────────────────────────────────
        update_status("🚀 Starting new assessment via primaryConversationWrapper...")
        primary_resp = start_primary_conversation(first_msg)
        new_aid = primary_resp.get("assessment_id")
        st.session_state.new_assessment_id = new_aid
        update_status(f"✅ New assessment created: ID={new_aid}", "ok")
        st.session_state.step = 2

        # ── Prepare answers from the original conversation ───────────────
        old_followups = [t for t in conv_history if "followup_question_en" in t]
        history_turn = next((t for t in old_followups if _is_history_q(t.get("followup_question_en", ""))), None)
        other_turns = [t for t in old_followups if t is not history_turn]
        match_by_q = st.session_state.get("match_by_question", True)
        used, order_ptr = set(), [0]

        def pick_answer(q_en: str, q_cat: str):
            """Return (answer, how). History question is always answered 'n/a'."""
            if _is_history_q(q_en):
                return HISTORY_ANSWER, "history question → n/a"
            if match_by_q:
                qn = (q_en or "").strip().lower()
                for i, t in enumerate(other_turns):          # 1) same question text
                    if i not in used and (t.get("followup_question_en") or "").strip().lower() == qn:
                        used.add(i); return (t.get("response") or "n/a"), "same question"
                for i, t in enumerate(other_turns):          # 2) same category
                    if i not in used and q_cat and (t.get("category") or "") == q_cat:
                        used.add(i); return (t.get("response") or "n/a"), f"same category '{q_cat}'"
                return "n/a", "no matching old question → n/a"
            i = order_ptr[0]                                  # order mode
            order_ptr[0] += 1
            if i < len(other_turns):
                return (other_turns[i].get("response") or "n/a"), f"by order #{i+1}"
            return "n/a", "no more old answers → n/a"

        if history_turn is not None:
            update_status(f"ℹ️ Original asked '{HISTORY_Q}' (app-side) — excluded from replay; answer is always '{HISTORY_ANSWER}'.")

        # ── STEP 4: Replay followup conversation ─────────────────────────
        replay_turns = []
        current_question = primary_resp.get("result", primary_resp)
        turn_idx = 0
        max_turns = max(len(other_turns) + 6, 15)

        # What did the server return first? If it is the history question we answer it
        # below like any other; otherwise it is an app-side step that we only log.
        def _q_text(cq):
            return (cq.get("en", "") if isinstance(cq, dict) else str(cq))
        if history_turn is not None and not _is_history_q(_q_text(current_question)):
            replay_turns.append({
                "turn": 0, "question_category": "app-side step",
                "question_en": HISTORY_Q,
                "answer_sent": f"{HISTORY_ANSWER}  (inserted into the new conversation_history)",
                "how": "front-end step: not sent to the API, inserted into the new report after the initial complaint",
            })

        update_status(f"🔄 Replaying with {len(other_turns)} old answers (mode: {'match by question' if match_by_q else 'by order'})...")

        while turn_idx < max_turns:
            if isinstance(current_question, dict):
                q_en = current_question.get("en", "")
                q_cat = current_question.get("category", "") or ""
            else:
                q_en = str(current_question)
                q_cat = ""

            answer, how = pick_answer(q_en, q_cat)

            update_status(f"  [{turn_idx+1}] Q: \"{q_en[:60]}\" → A: \"{answer[:50]}\"  ({how})")

            replay_turns.append({
                "turn": turn_idx + 1,
                "question_category": q_cat,
                "question_en": q_en,
                "answer_sent": answer,
                "how": how,
            })

            try:
                followup_resp = send_followup(new_aid, answer)
            except Exception as e:
                update_status(f"❌ Followup API error: {e}", "err")
                break

            if is_session_end(followup_resp):
                update_status("🏁 Session ended by server.", "ok")
                st.session_state.session_end_response = followup_resp
                replay_turns[-1]["session_end"] = True
                break

            current_question = followup_resp
            turn_idx += 1
            time.sleep(0.3)  # polite rate limiting

        st.session_state.replay_turns = replay_turns
        st.session_state.step = 3

        # ── STEP 5: Fetch new report ──────────────────────────────────────
        update_status(f"📥 Fetching new report for assessment_id={new_aid}...")
        new_report = None
        for attempt in range(1, POLL_ATTEMPTS + 1):
            time.sleep(POLL_DELAY_S)
            new_report = fetch_report(new_aid)
            ready, missing = report_is_ready(new_report)
            if ready:
                update_status(f"✅ New report complete (attempt {attempt}).", "ok")
                break
            update_status(f"  ⏳ Attempt {attempt}/{POLL_ATTEMPTS}: still missing {', '.join(missing)} — retrying in {POLL_DELAY_S}s")
        else:
            update_status(f"⚠️ New report still missing {', '.join(missing)} after {POLL_ATTEMPTS} tries. "
                          "Showing what the server returned.", "err")
        new_report = inject_history_turn(new_report)
        update_status(f"➕ Inserted '{HISTORY_Q}' → '{HISTORY_ANSWER}' after the initial complaint (front-end step).")
        st.session_state.new_report = new_report
        st.session_state.new_fields = extract_fields(new_report)
        st.session_state.step = 4

        update_status("🎉 Automation complete!", "ok")
        st.session_state.running = False

    except requests.exceptions.HTTPError as e:
        err = f"HTTP {e.response.status_code}: {e.response.text[:200]}"
        update_status(f"❌ {err}", "err")
        st.session_state.error = err
        st.session_state.running = False
    except Exception as e:
        update_status(f"❌ Unexpected error: {e}", "err")
        st.session_state.error = str(e)
        st.session_state.running = False


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("""
    <div style="padding: 8px 0 20px 0;">
        <div style="font-size:1.1rem;font-weight:700;color:#e6edf3;letter-spacing:-0.02em;">🩺 O-Health</div>
        <div style="font-size:0.72rem;color:#6e7681;margin-top:2px;">API Automation Suite</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-label">Assessment Input</div>', unsafe_allow_html=True)

    assessment_id_input = st.number_input(
        "Assessment ID",
        min_value=1,
        value=41023,
        step=1,
        help="Enter the assessment ID to fetch and replay"
    )

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    st.checkbox(
        "Match answers by question",
        value=True, key="match_by_question",
        help="ON: each new question gets the answer of the same question from the old report "
             "(unmatched new questions get 'n/a'). OFF: old answers are replayed strictly in order. "
             "The 'history of any illness' question is always answered 'n/a'."
    )
    run_btn = st.button("▶ Run Automation", use_container_width=True)

    st.markdown("---")
    st.markdown('<div class="section-label">Pipeline Steps</div>', unsafe_allow_html=True)

    steps = [
        ("1", "Fetch Original Report"),
        ("2", "Start New Assessment"),
        ("3", "Replay Conversation"),
        ("4", "Fetch New Report"),
    ]
    step_colors = {
        0: "#6e7681",
        1: "#2ea4ff",
        2: "#2ea4ff",
        3: "#2ea4ff",
        4: "#3dd68c",
    }
    completed = st.session_state.step
    for num, label in steps:
        n = int(num)
        color = "#3dd68c" if completed >= n else ("#f0883e" if st.session_state.running and completed == n-1 else "#6e7681")
        icon = "✓" if completed >= n else ("⟳" if st.session_state.running and completed == n-1 else "○")
        st.markdown(f"""
        <div style="display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px solid #1c2333;">
            <span style="color:{color};font-size:0.9rem;font-weight:700">{icon}</span>
            <span style="font-size:0.8rem;color:{'#e6edf3' if completed>=n else '#6e7681'}">{label}</span>
        </div>""", unsafe_allow_html=True)

    if st.session_state.new_assessment_id:
        st.markdown(f"""
        <div style="margin-top:16px;padding:10px;background:#0d1f33;border:1px solid #1d3a5f;border-radius:8px">
            <div style="font-size:0.7rem;color:#2ea4ff;font-weight:600;margin-bottom:4px">NEW ASSESSMENT ID</div>
            <div style="font-family:'JetBrains Mono',monospace;font-size:1rem;color:#e6edf3;font-weight:700">{st.session_state.new_assessment_id}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("---")
    if st.button("🔄 Reset", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# MAIN HEADER
# ─────────────────────────────────────────────────────────────────────────────

st.markdown("""
<div class="app-header">
    <div class="logo">🩺</div>
    <div>
        <h1>O-Health API Automator</h1>
        <p>Automate clinical assessment replay &amp; report comparison</p>
    </div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# RUN TRIGGER
# ─────────────────────────────────────────────────────────────────────────────

if run_btn:
    # Reset previous run
    st.session_state.step = 0
    st.session_state.logs = []
    st.session_state.old_report = None
    st.session_state.old_fields = None
    st.session_state.new_report = None
    st.session_state.new_fields = None
    st.session_state.conv_history = []
    st.session_state.new_assessment_id = None
    st.session_state.replay_turns = []
    st.session_state.session_end_response = None
    st.session_state.running = True
    st.session_state.error = None

    log_ph = st.empty()
    status_ph = st.empty()
    run_automation(int(assessment_id_input), log_ph, status_ph)
    st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# ERROR BANNER
# ─────────────────────────────────────────────────────────────────────────────

if st.session_state.error:
    st.markdown(f"""
    <div style="background:#1a0a0a;border:1px solid #f85149;border-radius:8px;padding:14px 18px;margin-bottom:16px;color:#f85149">
        ❌ <strong>Error:</strong> {st.session_state.error}
    </div>""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# LIVE LOG (while running)
# ─────────────────────────────────────────────────────────────────────────────

if st.session_state.logs and st.session_state.step < 4:
    with st.expander("📋 Execution Log", expanded=True):
        lines = "".join(
            f'<div class="log-line {e["level"]}">[{e["ts"]}] {e["msg"]}</div>'
            for e in st.session_state.logs
        )
        st.markdown(
            f'<div style="max-height:260px;overflow-y:auto;'
            f'background:#0a0e13;border-radius:6px;padding:12px">{lines}</div>',
            unsafe_allow_html=True
        )


# ─────────────────────────────────────────────────────────────────────────────
# RESULTS (only when we have data)
# ─────────────────────────────────────────────────────────────────────────────

if not st.session_state.old_report:
    # Splash
    st.markdown("""
    <div style="text-align:center;padding:80px 20px;color:#6e7681">
        <div style="font-size:3rem;margin-bottom:16px">🩺</div>
        <div style="font-size:1.1rem;font-weight:600;color:#8b949e;margin-bottom:8px">Enter an Assessment ID and run the automation</div>
        <div style="font-size:0.85rem">The tool will fetch the original report, replay the conversation, and compare results.</div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ─────────────────────────────────────────────────────────────────────────────
# TWO-COLUMN LAYOUT
# ─────────────────────────────────────────────────────────────────────────────

old_rep = st.session_state.old_report
new_rep = st.session_state.new_report
conv_of = lambda r: (r.get("final_report", r) or {}).get("conversation_history", []) if r else []

tab_old, tab_new, tab_cmp, tab_conv, tab_replay, tab_json = st.tabs([
    "📘 Old Report", "📗 New Report", "📊 Comparison",
    "💬 Conversations", "🔄 Replay Log", "🧾 JSON",
])

with tab_old:
    render_report_cards(old_rep, "old")

with tab_new:
    if new_rep:
        render_report_cards(new_rep, "new")
    else:
        st.info("New report not available yet — run the automation first.")

with tab_cmp:
    render_comparison_grid(old_rep, new_rep)

with tab_conv:
    cl, cr = st.columns(2, gap="large")
    with cl:
        st.markdown("<div style='font-size:0.8rem;font-weight:700;color:#2ea4ff;margin-bottom:10px'>● OLD conversation</div>",
                    unsafe_allow_html=True)
        render_conversation(conv_of(old_rep))
    with cr:
        st.markdown("<div style='font-size:0.8rem;font-weight:700;color:#3dd68c;margin-bottom:10px'>● NEW conversation</div>",
                    unsafe_allow_html=True)
        if new_rep:
            render_conversation(conv_of(new_rep))
        else:
            st.info("New report not available yet.")

with tab_replay:
    render_replay_log()

with tab_json:
    jo, jn = st.tabs(["Old JSON", "New JSON"])
    with jo:
        render_json_block(old_rep)
        st.download_button("⬇ Download Old Report JSON", data=json.dumps(old_rep, indent=2),
                           file_name=f"old_report_{old_rep.get('assessment_id', 'old')}.json", mime="application/json")
    with jn:
        if new_rep:
            render_json_block(new_rep)
            st.download_button("⬇ Download New Report JSON", data=json.dumps(new_rep, indent=2),
                               file_name=f"new_report_{st.session_state.new_assessment_id}.json", mime="application/json")
        else:
            st.info("New report not yet fetched.")


# ─────────────────────────────────────────────────────────────────────────────
# EXECUTION LOG (collapsible at bottom)
# ─────────────────────────────────────────────────────────────────────────────

if st.session_state.logs and st.session_state.step >= 4:
    with st.expander("📋 Full Execution Log", expanded=False):
        lines = "".join(
            f'<div class="log-line {e["level"]}">[{e["ts"]}] {e["msg"]}</div>'
            for e in st.session_state.logs
        )
        st.markdown(
            f'<div style="max-height:300px;overflow-y:auto;'
            f'background:#0a0e13;border-radius:6px;padding:12px">{lines}</div>',
            unsafe_allow_html=True
        )

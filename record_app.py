"""Record speech, transcribe it on the O-Health server, log it to Google Drive + Sheets."""
import hashlib
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st

import google_store

USERS = ["Amulya", "Abhishek", "Shivam", "Rukmani", "Gaurav", "Tarun", "Vamsi", "Guest"]

# /convertSpeechToText only accepts the name of a file already on the server.
# /streamlitTranscribe saves the upload under our filename and returns the same result.
API_URL = "http://prod.o-health.in:5009/streamlitTranscribe"
API_TIMEOUT_S = 120
TIMEZONE = ZoneInfo("Asia/Kolkata")


# Removes the recorder's own "Download as WAV" button.
HIDE_DOWNLOAD_CSS = """<style>
[data-testid="stAudioInput"] button[aria-label^="Download as WAV"] { display: none; }
</style>"""


def make_filename(user: str) -> str:
    """streamlit_<hour>_<min>_<sec>_<date>_<user>.wav, in Indian time."""
    return datetime.now(TIMEZONE).strftime(f"streamlit_%H_%M_%S_%Y-%m-%d_{user}.wav")


def transcribe(filename: str, audio: bytes) -> dict:
    """Send the audio to the server and return only the fields we use, plus the RTT."""
    start = time.perf_counter()
    response = requests.post(
        API_URL,
        files={"file": (filename, audio, "audio/wav")},
        data={"client_filename": filename},
        timeout=API_TIMEOUT_S,
    )
    rtt = time.perf_counter() - start
    response.raise_for_status()
    body = response.json()
    return {
        "file": body.get("file", filename),
        "audio_duration_seconds": body.get("audio_duration_seconds"),
        "raw_transcription": body.get("raw_hindi", ""),  # this endpoint's name for it
        "corrected_hindi": body.get("corrected_hindi", ""),
        "english_translation": body.get("english_translation", ""),
        "rtt_seconds": round(rtt, 3),
        "corrected_hindi_words": body.get("corrected_hindi_words", ""),
        "guardrail_changes": body.get("guardrail_changes", []),
        "guardrail_suggestions": body.get("guardrail_suggestions", []),
    }


def choose_user() -> None:
    st.subheader("Who are you?")
    columns = st.columns(2)
    for i, name in enumerate(USERS):
        if columns[i % 2].button(name, key=f"user_{name}", width="stretch"):
            # Kept in the page address, so refreshing or bookmarking remembers the user.
            st.query_params["user"] = name
            st.rerun()


def show_result(result: dict) -> None:
    st.markdown("**File**")
    st.code(result["file"], language=None)
    left, right = st.columns(2)
    duration = result["audio_duration_seconds"]
    left.metric("Audio duration", "–" if duration is None else f"{duration:.2f} s")
    right.metric("Request RTT", f"{result['rtt_seconds']:.2f} s")
    for label, key in (
        ("Raw transcription", "raw_transcription"),
        ("Corrected Hindi", "corrected_hindi"),
        ("English translation", "english_translation"),
    ):
        st.markdown(f"**{label}**")
        st.info(result[key] or "(empty)")
    with st.expander("More details"):
        st.markdown("**corrected_hindi_words**")
        st.text(result["corrected_hindi_words"] or "(empty)")
        for key in ("guardrail_changes", "guardrail_suggestions"):
            st.markdown(f"**{key}**")
            if result[key]:
                st.json(result[key])
            else:
                st.text("None")


def process(rec: dict, user: str) -> None:
    """Do whatever steps are still outstanding. Safe to call again after a failure."""
    rec["error"] = None
    if rec["result"] is None:
        try:
            with st.spinner("Transcribing…"):
                rec["result"] = transcribe(rec["filename"], rec["audio"])
        except (requests.RequestException, ValueError) as exc:
            rec["error"] = f"The speech server did not return a result: {exc}"
            return
    try:
        with st.spinner("Saving to Google Drive and Sheets…"):
            google_store.save(user, rec["filename"], rec["audio"], rec["result"])
        rec["logged"] = True
    except Exception as exc:  # the transcription must still be shown if Google fails
        rec["error"] = f"Not saved to Google: {exc}"


def show_player(file_id: str) -> None:
    """Play-only page, opened from the links in Google Sheets."""
    try:
        with st.spinner("Loading the recording…"):
            filename, audio_base64 = google_store.load(file_id)
    except Exception as exc:
        st.error(f"This recording could not be opened: {exc}")
        return
    st.markdown("**Recording**")
    st.code(filename, language=None)
    page = Path(__file__).with_name("player.html").read_text(encoding="utf-8")
    st.iframe(page.replace("__AUDIO__", audio_base64), height=80)


def main() -> None:
    st.set_page_config(page_title="O-Health Speech Recorder", page_icon="🎙️")
    st.title("🎙️ O-Health Speech Recorder")
    st.html(HIDE_DOWNLOAD_CSS)

    if "play" in st.query_params:
        show_player(st.query_params["play"])
        return

    user = st.query_params.get("user")
    if user not in USERS:
        choose_user()
        return

    name_col, change_col = st.columns([3, 1])
    name_col.markdown(f"Recording as **{user}**")
    if change_col.button("Change user"):
        st.query_params.clear()
        st.session_state.pop("rec", None)
        st.rerun()

    clip = st.audio_input("Press the microphone to start, press again to stop", key=f"mic_{user}")
    if clip is None:
        return

    # Streamlit reruns this script on every click, so only start work on a new recording.
    audio = clip.getvalue()
    clip_id = (user, clip.file_id, hashlib.sha256(audio).hexdigest())
    rec = st.session_state.get("rec")
    if rec is None or rec["id"] != clip_id:
        rec = {
            "id": clip_id,
            "filename": make_filename(user),
            "audio": audio,
            "result": None,
            "logged": False,
            "error": None,
        }
        st.session_state["rec"] = rec
        process(rec, user)

    if rec["error"]:
        st.error(rec["error"])
        if st.button("Try again"):
            process(rec, user)
            st.rerun()
    if rec["logged"]:
        st.success("Saved to Google Drive and Sheets")
    if rec["result"]:
        show_result(rec["result"])


main()

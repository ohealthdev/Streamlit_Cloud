"""Saves and plays recordings through the Apps Script (Code.gs) in the O-Health Google account."""
import base64
import threading
from collections import OrderedDict

import requests
import streamlit as st

TIMEOUT_S = 90
MEMORY_LIMIT = 150_000_000  # about 1 hour of audio; Streamlit Cloud has limited memory
LOGGED_FIELDS = [
    "audio_duration_seconds",
    "raw_transcription",
    "corrected_hindi",
    "english_translation",
    "rtt_seconds",
]


def _call(payload: dict) -> dict:
    cfg = st.secrets["google"]
    try:
        response = requests.post(
            cfg["script_url"],
            json={"secret": cfg["script_secret"], **payload},
            timeout=TIMEOUT_S,
        )
    except requests.RequestException as exc:
        # The exception's own text can contain the script address, so don't show it.
        raise RuntimeError(f"could not reach Google ({type(exc).__name__})") from exc
    try:
        reply = response.json()
    except ValueError:
        raise RuntimeError(
            f"Google sent a web page instead of a reply (status {response.status_code}). "
            "Check script_url and that the web app's access is set to Anyone."
        ) from None
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "unknown error"))
    return reply


@st.cache_resource
def _memory() -> tuple[OrderedDict, threading.Lock]:
    """Recordings kept in memory, shared by all visitors until the app restarts."""
    return OrderedDict(), threading.Lock()


def _remember(file_id: str, filename: str, audio_base64: str) -> None:
    recordings, lock = _memory()
    with lock:
        recordings[file_id] = (filename, audio_base64)
        recordings.move_to_end(file_id)
        while sum(len(audio) for _, audio in recordings.values()) > MEMORY_LIMIT:
            recordings.popitem(last=False)  # drop the one unused for longest


def save(user: str, filename: str, audio: bytes, result: dict) -> None:
    """Store the audio in the user's Drive folder and add a row to their tab.

    Safe to repeat: the script skips anything already saved under this filename.
    """
    audio_base64 = base64.b64encode(audio).decode()
    reply = _call(
        {
            "user": user,
            "filename": filename,
            "audio_base64": audio_base64,
            "result": {key: result[key] for key in LOGGED_FIELDS},
        }
    )
    if reply.get("file_id"):
        _remember(reply["file_id"], filename, audio_base64)


def load(file_id: str) -> tuple[str, str]:
    """Return a saved recording's filename and its audio as base64."""
    recordings, lock = _memory()
    with lock:
        if file_id in recordings:
            recordings.move_to_end(file_id)
            return recordings[file_id]
    reply = _call({"action": "play", "file_id": file_id})
    _remember(file_id, reply["filename"], reply["audio_base64"])
    return reply["filename"], reply["audio_base64"]

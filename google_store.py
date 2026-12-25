"""Saves and plays recordings through the Apps Script (Code.gs) in the O-Health Google account."""
import base64

import requests
import streamlit as st

TIMEOUT_S = 90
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


def save(user: str, filename: str, audio: bytes, result: dict) -> None:
    """Store the audio in the user's Drive folder and add a row to their tab.

    Safe to repeat: the script skips anything already saved under this filename.
    """
    _call(
        {
            "user": user,
            "filename": filename,
            "audio_base64": base64.b64encode(audio).decode(),
            "result": {key: result[key] for key in LOGGED_FIELDS},
        }
    )


def load(file_id: str) -> tuple[str, str]:
    """Return a saved recording's filename and its audio as base64."""
    reply = _call({"action": "play", "file_id": file_id})
    return reply["filename"], reply["audio_base64"]

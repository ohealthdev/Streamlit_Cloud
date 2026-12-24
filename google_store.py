"""Saves a recording through the Apps Script (Code.gs) in the O-Health Google account."""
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


def save(user: str, filename: str, audio: bytes, result: dict) -> None:
    """Store the audio in the user's Drive folder and add a row to their tab.

    Safe to repeat: the script skips anything already saved under this filename.
    """
    cfg = st.secrets["google"]
    try:
        response = requests.post(
            cfg["script_url"],
            json={
                "secret": cfg["script_secret"],
                "user": user,
                "filename": filename,
                "audio_base64": base64.b64encode(audio).decode(),
                "result": {key: result[key] for key in LOGGED_FIELDS},
            },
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

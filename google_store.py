"""Google Drive upload and Google Sheets logging, acting as the O-Health Google account."""
import streamlit as st
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

# Only gives access to files this app created, not the rest of the account's Drive.
SCOPES = ["https://www.googleapis.com/auth/drive.file"]
TOKEN_URI = "https://oauth2.googleapis.com/token"
DRIVE_URL = "https://www.googleapis.com/drive/v3/files"
FOLDER_TYPE = "application/vnd.google-apps.folder"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
SHEETS_URL = "https://sheets.googleapis.com/v4/spreadsheets"
TIMEOUT_S = 60

HEADERS = [
    "file",
    "audio_duration_seconds",
    "raw_transcription",
    "corrected_hindi",
    "english_translation",
    "rtt_seconds",
]


def _session() -> AuthorizedSession:
    cfg = st.secrets["google"]
    return AuthorizedSession(
        Credentials(
            token=None,
            refresh_token=cfg["refresh_token"],
            client_id=cfg["client_id"],
            client_secret=cfg["client_secret"],
            token_uri=TOKEN_URI,
            scopes=SCOPES,
        )
    )


def _check(response):
    if not response.ok:
        raise RuntimeError(f"Google returned {response.status_code}: {response.text[:300]}")
    return response


def create_folder(session, name: str, parent_id: str = None) -> str:
    body = {"name": name, "mimeType": FOLDER_TYPE}
    if parent_id:
        body["parents"] = [parent_id]
    return _check(session.post(DRIVE_URL, json=body, timeout=TIMEOUT_S)).json()["id"]


def _user_folder(session, user: str) -> str:
    """Return the user's folder inside the recordings folder, creating it if missing."""
    parent_id = st.secrets["google"]["folder_id"]
    query = (
        f"name = '{user}' and '{parent_id}' in parents "
        f"and mimeType = '{FOLDER_TYPE}' and trashed = false"
    )
    params = {"q": query, "orderBy": "createdTime", "fields": "files(id)"}
    found = _check(session.get(DRIVE_URL, params=params, timeout=TIMEOUT_S)).json()["files"]
    return found[0]["id"] if found else create_folder(session, user, parent_id)


def upload_audio(user: str, filename: str, audio: bytes) -> str:
    """Upload the WAV to the user's own Drive folder and return its link."""
    session = _session()
    folder_id = _user_folder(session, user)
    # Resumable upload: the simple kind is limited to 5 MB (under 3 minutes of audio).
    start = _check(
        session.post(
            UPLOAD_URL,
            params={"uploadType": "resumable", "fields": "id,webViewLink"},
            json={"name": filename, "parents": [folder_id]},
            headers={"X-Upload-Content-Type": "audio/wav"},
            timeout=TIMEOUT_S,
        )
    )
    done = _check(
        session.put(
            start.headers["Location"],
            data=audio,
            headers={"Content-Type": "audio/wav"},
            timeout=TIMEOUT_S,
        )
    )
    return done.json()["webViewLink"]


def _text(value) -> dict:
    return {"userEnteredValue": {"stringValue": str(value or "")}}


def _number(value) -> dict:
    return {} if value is None else {"userEnteredValue": {"numberValue": value}}


def header_row() -> dict:
    bold = {"textFormat": {"bold": True}}
    return {"values": [{**_text(h), "userEnteredFormat": bold} for h in HEADERS]}


def result_row(result: dict, drive_url: str) -> dict:
    link = f'=HYPERLINK("{drive_url}", "{result["file"]}")'
    return {
        "values": [
            {"userEnteredValue": {"formulaValue": link}},
            _number(result["audio_duration_seconds"]),
            _text(result["raw_transcription"]),
            _text(result["corrected_hindi"]),
            _text(result["english_translation"]),
            _number(result["rtt_seconds"]),
        ]
    }


def _append_request(sheet_id: int, row: dict) -> dict:
    fields = "userEnteredValue,userEnteredFormat.textFormat.bold"
    return {"appendCells": {"sheetId": sheet_id, "rows": [row], "fields": fields}}


def append_row(user: str, result: dict, drive_url: str) -> None:
    """Add one row to the user's own tab, creating the tab if it is missing."""
    session = _session()
    base = f"{SHEETS_URL}/{st.secrets['google']['spreadsheet_id']}"
    info = _check(
        session.get(base, params={"fields": "sheets.properties(sheetId,title)"}, timeout=TIMEOUT_S)
    ).json()
    tabs = {s["properties"]["title"]: s["properties"]["sheetId"] for s in info["sheets"]}

    if user not in tabs:
        reply = _check(
            session.post(
                f"{base}:batchUpdate",
                json={"requests": [{"addSheet": {"properties": {"title": user}}}]},
                timeout=TIMEOUT_S,
            )
        ).json()
        tabs[user] = reply["replies"][0]["addSheet"]["properties"]["sheetId"]
        requests_ = [_append_request(tabs[user], header_row())]
    else:
        requests_ = []

    requests_.append(_append_request(tabs[user], result_row(result, drive_url)))
    _check(session.post(f"{base}:batchUpdate", json={"requests": requests_}, timeout=TIMEOUT_S))

"""Google Drive adapter.

The sync file lives in a visible "Contact Manager" folder in My Drive. The
``drive.file`` scope only lets the app see files it created itself.

Setup: download an OAuth client of type "Desktop app" from Google Cloud Console
and save it as ``%APPDATA%\\ContactManager\\google_client.json``. The first
sync opens a browser to sign in; the resulting token is stored next to it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from google.auth.exceptions import GoogleAuthError, RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaInMemoryUpload

from contact_manager.sync.service import SyncError

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_NAME = "Contact Manager"
FILE_NAME = "contacts-sync.json"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "ContactManager"
CLIENT_FILE = CONFIG_DIR / "google_client.json"
TOKEN_FILE = CONFIG_DIR / "google_token.json"
FOLDER_MIME = "application/vnd.google-apps.folder"


class SyncSetupError(SyncError):
    """Google sign-in is not configured yet."""


def _load_credentials() -> Credentials:
    if not CLIENT_FILE.is_file():
        raise SyncSetupError(
            "Google sync is not set up yet.\n\n"
            "Create an OAuth client of type 'Desktop app' in Google Cloud Console, "
            "enable the Google Drive API, and save the downloaded JSON as:\n"
            f"{CLIENT_FILE}"
        )

    credentials: Credentials | None = None
    if TOKEN_FILE.is_file():
        credentials = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    try:
        if (
            credentials is not None
            and not credentials.valid
            and credentials.refresh_token
        ):
            try:
                credentials.refresh(Request())
            except RefreshError:
                # The stored token was revoked or expired for good: sign in again.
                credentials = None
        if credentials is None or not credentials.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
            credentials = flow.run_local_server(port=0)
    except GoogleAuthError as error:
        raise SyncError(f"Google sign-in failed: {error}") from error

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")
    return credentials


class GoogleDriveStore:
    def __init__(self, service: Any) -> None:
        self.service = service
        self.folder_id: str | None = None

    @classmethod
    def connect(cls) -> GoogleDriveStore:
        credentials = _load_credentials()
        service = build("drive", "v3", credentials=credentials, cache_discovery=False)
        return cls(service)

    def read(self) -> dict[str, Any] | None:
        try:
            file_id = self._find_file_id()
            if file_id is None:
                return None
            content = self.service.files().get_media(fileId=file_id).execute()
            return json.loads(content.decode("utf-8"))
        except HttpError as error:
            raise SyncError(f"Reading from Google Drive failed: {error}") from error
        except (ValueError, UnicodeDecodeError) as error:
            raise SyncError("The sync file on Google Drive is damaged.") from error

    def write(self, document: dict[str, Any]) -> None:
        body = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
        media = MediaInMemoryUpload(body, mimetype="application/json")
        try:
            file_id = self._find_file_id()
            if file_id is None:
                self.service.files().create(
                    body={
                        "name": FILE_NAME,
                        "parents": [self._ensure_folder()],
                        "mimeType": "application/json",
                    },
                    media_body=media,
                    fields="id",
                ).execute()
            else:
                self.service.files().update(
                    fileId=file_id, media_body=media, fields="id"
                ).execute()
        except HttpError as error:
            raise SyncError(f"Writing to Google Drive failed: {error}") from error

    def _ensure_folder(self) -> str:
        if self.folder_id is None:
            query = (
                f"name = '{FOLDER_NAME}' and mimeType = '{FOLDER_MIME}' "
                "and trashed = false"
            )
            found = self.service.files().list(q=query, fields="files(id)").execute()
            files = found.get("files", [])
            if files:
                self.folder_id = files[0]["id"]
            else:
                created = (
                    self.service.files()
                    .create(
                        body={"name": FOLDER_NAME, "mimeType": FOLDER_MIME},
                        fields="id",
                    )
                    .execute()
                )
                self.folder_id = created["id"]
        return self.folder_id

    def _find_file_id(self) -> str | None:
        folder_id = self._ensure_folder()
        query = f"name = '{FILE_NAME}' and '{folder_id}' in parents and trashed = false"
        found = self.service.files().list(q=query, fields="files(id)").execute()
        files = found.get("files", [])
        return files[0]["id"] if files else None

import os
from pathlib import Path
from typing import List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# --- 定数定義 (オリジナルの状態) ---
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
CONFIG_DIR = Path.home() / ".config" / "gsheet-yt-dlp"
TOKEN_PATH = CONFIG_DIR / "token.json"
CREDENTIALS_PATH = CONFIG_DIR / "credentials.json"


def _get_credentials() -> Optional[Credentials]:
    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # GUIアプリでは、認証情報はUploaderタブと同じものを共有するため、
            # このCLI用のパスは実際には使われない想定。
            # 本来は認証ロジックを共通化すべき。
            print(f"Error: Credentials file not found at {CREDENTIALS_PATH}")
            return None
        
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(TOKEN_PATH, "w") as token:
            token.write(creds.to_json())
    
    return creds


def fetch_video_ids(sheet_id: str, sheet_range: str) -> Optional[List[str]]:
    # GUIアプリでは、認証はUI側で処理されたcredsオブジェクトを
    # 受け取るのが望ましいが、ここでは元の実装を維持する。
    # 認証部分はtiktok_downloader/src/main.pyで直接処理される。
    pass
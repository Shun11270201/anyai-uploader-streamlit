import os
import re
import time
import tempfile
import streamlit as st
from typing import Optional

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.service_account import Credentials as ServiceAccountCredentials

SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']

def extract_id_from_input(text: str) -> str:
    text = (text or '').strip()
    m = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', text)
    if m: return m.group(1)
    m = re.search(r'/folders/([a-zA-Z0-9-_]+)', text)
    if m: return m.group(1)
    return text

def find_file(video_id: str, search_path: str) -> Optional[str]:
    for root, _, files in os.walk(search_path):
        for filename in files:
            if video_id in filename:
                return os.path.join(root, filename)
    return None

def get_credentials(use_service_account: bool, uploaded_client_json: Optional[bytes]) -> Credentials:
    # Prefer Streamlit Cloud secrets for service account
    if use_service_account:
        sa_info = None
        try:
            sa_info = st.secrets.get("gcp_service_account", None)
        except Exception:
            sa_info = None
        if sa_info:
            return ServiceAccountCredentials.from_service_account_info(sa_info, scopes=SCOPES)
        # Fallback: uploaded JSON file for service account
        if uploaded_client_json:
            import json
            info = json.loads(uploaded_client_json.decode('utf-8'))
            return ServiceAccountCredentials.from_service_account_info(info, scopes=SCOPES)
        st.stop()

    # Installed app flow (local use)
    home = os.path.expanduser('~')
    token_path = os.path.join(home, 'token.json')
    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Save uploaded client json to temp if provided; else try default Downloads path
            client_path = None
            if uploaded_client_json:
                fd, temp_path = tempfile.mkstemp(suffix='.json')
                with os.fdopen(fd, 'wb') as f:
                    f.write(uploaded_client_json)
                client_path = temp_path
            else:
                dl = os.path.join(home, 'Downloads', 'AnyAgent_OAuth_1.json')
                if os.path.exists(dl):
                    client_path = dl
            if not client_path:
                st.error('OAuthクライアントJSONが見つかりません。JSONをアップロードしてください。')
                st.stop()
            flow = InstalledAppFlow.from_client_secrets_file(client_path, SCOPES)
            try:
                # 通常は自動で既定ブラウザが開きます
                creds = flow.run_local_server(port=0)
            except Exception:
                # ブラウザが見つからない/開けない環境向けフォールバック（ローカルのみ有効）
                st.warning('既定ブラウザの自動起動に失敗しました。ローカル環境で以下のURLを開き、認可してください: http://localhost:8504')
                creds = flow.run_local_server(port=8504, open_browser=False)
        with open(token_path, 'w') as token:
            token.write(creds.to_json())
    return creds

st.set_page_config(page_title='AnyAI Uploader (Streamlit)', page_icon='📤', layout='wide')

st.title('📤 AnyAI Dashboard Uploader – Streamlit UI')
st.caption('Google Drive への動画アップロード + シート更新（ローカル/サービスアカウント対応）')

with st.sidebar:
    st.header('認証設定')
    mode = st.radio('認証モード', options=['ローカルOAuth（PC内token.json）', 'サービスアカウント'], index=0)
    uploaded_client = None
    if mode == 'サービスアカウント':
        st.info('Streamlit Cloud では secrets の gcp_service_account を推奨。ローカルでもサービスアカウントJSONをアップロード可能です。')
        uploaded_client = st.file_uploader('サービスアカウントJSON（任意）', type=['json'])
        use_sa = True
    else:
        st.info('ローカル実行向け。ブラウザでGoogleログインします。client JSON を未アップロードの場合は ~/Downloads/AnyAgent_OAuth_1.json を探します。')
        uploaded_client = st.file_uploader('OAuthクライアントJSON（任意）', type=['json'])
        use_sa = False

st.subheader('入力')
col1, col2 = st.columns(2)
with col1:
    sheet_input = st.text_input('Google Sheet URL or ID', help='例: https://docs.google.com/spreadsheets/d/xxxxx/ または ID そのもの')
    tab_name = st.text_input('シートのタブ名', value='RawData')
    name_range = st.text_input('氏名の列範囲', value='B2:B')
    video_id_range = st.text_input('Video ID の列範囲', value='C2:C')
with col2:
    drive_input = st.text_input('Google Drive フォルダ URL or ID', help='例: https://drive.google.com/drive/folders/xxxxx または ID そのもの')
    paste_range = st.text_input('Driveリンク貼付け範囲', value='D2:D')
    search_path = st.text_input('ローカル検索パス', value=os.path.join(os.path.expanduser('~'), 'Downloads'))

run = st.button('処理を実行', type='primary')
status = st.empty()
log_area = st.container()

def log(msg: str):
    with log_area:
        st.write(msg)

if run:
    sheet_id = extract_id_from_input(sheet_input)
    drive_folder_id = extract_id_from_input(drive_input)
    if not all([sheet_id, drive_folder_id, tab_name, name_range, video_id_range, paste_range]):
        st.error('すべての入力が必要です。')
        st.stop()

    try:
        with st.status('認証しています...', expanded=True) as s:
            creds = get_credentials(use_sa, uploaded_client.read() if uploaded_client else None)
            s.update(label='Googleサービスに接続しています...')
            sheets_service = build('sheets', 'v4', credentials=creds)
            drive_service = build('drive', 'v3', credentials=creds)
            s.update(label='接続完了', state='complete')

        def parse_range(range_str: str):
            m = re.match(r"([A-Z]+)(\d+):[A-Z]*", range_str.strip())
            if not m:
                raise ValueError(f"Invalid range format: '{range_str}'. 例: 'A2:A'")
            return m.group(1), int(m.group(2))

        paste_col, _ = parse_range(paste_range)
        name_col, name_start_row = parse_range(name_range)
        video_id_col, video_id_start_row = parse_range(video_id_range)
        start_row = name_start_row

        with st.status('シートからデータ取得中...', expanded=False):
            read_ranges = [f"{tab_name}!{name_range}", f"{tab_name}!{video_id_range}"]
            result = sheets_service.spreadsheets().values().batchGet(spreadsheetId=sheet_id, ranges=read_ranges).execute()
            value_ranges = result.get('valueRanges', [])
        if len(value_ranges) < 2:
            st.error(f"'{tab_name}' から範囲を取得できません。")
            st.stop()
        drive_filenames = [item[0] for item in (value_ranges[0].get('values', []) or []) if item]
        video_ids = [item[0] for item in (value_ranges[1].get('values', []) or []) if item]
        num_rows = min(len(drive_filenames), len(video_ids))
        st.info(f'対象行数: {num_rows}')

        progress = st.progress(0)
        for i in range(num_rows):
            drive_filename = drive_filenames[i]
            video_id = video_ids[i]
            current_row_index = start_row + i
            log(f"\n--- Row {current_row_index}: {drive_filename} ---")
            log(f"> 検索: video_id='{video_id}' in {search_path}")
            local_filepath = find_file(video_id, search_path)
            if not local_filepath:
                log("X ファイルが見つかりません。スキップ。")
                progress.progress(min((i+1)/num_rows, 1.0))
                continue
            log(f"✓ 見つかりました: {local_filepath}")
            log("> Driveへアップロード中...")
            file_metadata = {'name': drive_filename, 'parents': [drive_folder_id]}
            media = MediaFileUpload(local_filepath, mimetype='video/mp4', resumable=True)
            file = drive_service.files().create(body=file_metadata, media_body=media, fields='id, webViewLink').execute()
            drive_link = file.get('webViewLink')
            log(f"✓ アップロード完了: {drive_link}")

            update_range = f'{tab_name}!{paste_col}{current_row_index}'
            sheets_service.spreadsheets().values().update(
                spreadsheetId=sheet_id, range=update_range,
                valueInputOption='USER_ENTERED', body={'values': [[drive_link]]}
            ).execute()
            log("✓ シート更新完了")

            try:
                os.remove(local_filepath)
                log(f"✓ ローカルファイル削除: {os.path.basename(local_filepath)}")
            except OSError as e:
                log(f"X 削除エラー: {e}")
            progress.progress(min((i+1)/num_rows, 1.0))

        st.success('処理完了')
    except HttpError as e:
        st.error(f'Google API エラー: {e}')
    except Exception as e:
        st.error(f'想定外のエラー: {e}')

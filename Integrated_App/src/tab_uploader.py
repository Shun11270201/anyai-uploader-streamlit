import os
import sys
import threading
import queue
import re
import tkinter as tk
import ttkbootstrap as ttk
import logging

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

HOME_DIR = os.path.expanduser('~')
CREDENTIALS_FILE = get_resource_path('AnyAgent_OAuth_1.json')
TOKEN_FILE = os.path.join(HOME_DIR, 'token.json')
SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']

def find_file(video_id, search_path):
    for root, _, files in os.walk(search_path):
        for filename in files:
            if video_id in filename:
                return os.path.join(root, filename)
    return None

def extract_id_from_input(text):
    text = text.strip()
    sheet_match = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', text)
    if sheet_match: return sheet_match.group(1)
    drive_match = re.search(r'/folders/([a-zA-Z0-9-_]+)', text)
    if drive_match: return drive_match.group(1)
    return text

class UploaderTab(ttk.Frame):
    def __init__(self, master, log_queue):
        super().__init__(master, padding="10")
        self.log_queue = log_queue
        self.processing_thread = None
        self.cancel_requested = threading.Event()

        controls_frame = ttk.Frame(self)
        controls_frame.pack(side=tk.TOP, fill=tk.X, anchor="n")

        ttk.Label(controls_frame, text="Google Sheet URL or ID:").pack(fill=tk.X, padx=5, pady=2)
        self.sheet_id_entry = ttk.Entry(controls_frame, font=("Helvetica", 12))
        self.sheet_id_entry.pack(fill=tk.X, padx=5, pady=2, ipady=4)

        ttk.Label(controls_frame, text="Google Drive Folder URL or ID:").pack(fill=tk.X, padx=5, pady=(10, 2))
        self.drive_folder_id_entry = ttk.Entry(controls_frame, font=("Helvetica", 12))
        self.drive_folder_id_entry.pack(fill=tk.X, padx=5, pady=2, ipady=4)

        # --- New UI Elements for Sheet Settings ---
        settings_frame = ttk.Labelframe(controls_frame, text="Sheet Settings", padding=10)
        settings_frame.pack(fill=tk.X, padx=5, pady=(15, 5))
        settings_frame.columnconfigure(1, weight=1)
        settings_frame.columnconfigure(3, weight=1)

        ttk.Label(settings_frame, text="Sheet Tab Name:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.tab_name_entry = ttk.Entry(settings_frame)
        self.tab_name_entry.insert(0, "RawData")
        self.tab_name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(settings_frame, text="Paste Link Range:").grid(row=0, column=2, padx=5, pady=5, sticky="w")
        self.paste_range_entry = ttk.Entry(settings_frame)
        self.paste_range_entry.insert(0, "D2:D")
        self.paste_range_entry.grid(row=0, column=3, padx=5, pady=5, sticky="ew")

        ttk.Label(settings_frame, text="Name Range:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.name_range_entry = ttk.Entry(settings_frame)
        self.name_range_entry.insert(0, "B2:B")
        self.name_range_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(settings_frame, text="Video ID Range:").grid(row=1, column=2, padx=5, pady=5, sticky="w")
        self.video_id_range_entry = ttk.Entry(settings_frame)
        self.video_id_range_entry.insert(0, "C2:C")
        self.video_id_range_entry.grid(row=1, column=3, padx=5, pady=5, sticky="ew")
        # --- End of New UI Elements ---

        button_frame = ttk.Frame(controls_frame)
        button_frame.pack(fill=tk.X, pady=20)
        
        self.run_button = ttk.Button(button_frame, text="Run Process", command=self.start_processing_thread, bootstyle="primary")
        self.run_button.pack(side=tk.LEFT, expand=True, fill=tk.X, ipady=5, padx=(0, 5))
        
        self.cancel_button = ttk.Button(button_frame, text="Cancel", command=self.request_cancel, bootstyle="danger", state="disabled")
        self.cancel_button.pack(side=tk.RIGHT, expand=True, fill=tk.X, ipady=5, padx=(5, 0))

    def log(self, message):
        self.log_queue.put(message)

    def start_processing_thread(self):
        sheet_input = self.sheet_id_entry.get()
        drive_input = self.drive_folder_id_entry.get()
        
        tab_name = self.tab_name_entry.get()
        name_range = self.name_range_entry.get()
        video_id_range = self.video_id_range_entry.get()
        paste_range = self.paste_range_entry.get()

        sheet_id = extract_id_from_input(sheet_input)
        drive_folder_id = extract_id_from_input(drive_input)

        if not all([sheet_id, drive_folder_id, tab_name, name_range, video_id_range, paste_range]):
            self.log("X Error: Please provide all inputs, including all Sheet Settings.")
            return

        self.run_button.config(state="disabled")
        self.cancel_button.config(state="normal")
        self.cancel_requested.clear()
        
        self.processing_thread = threading.Thread(
            target=self.process_data, 
            args=(sheet_id, drive_folder_id, tab_name, name_range, video_id_range, paste_range),
            daemon=True
        )
        self.processing_thread.start()

    def request_cancel(self):
        self.log("\n! INFO: Cancellation requested. Finishing current task...")
        self.cancel_requested.set()
        self.cancel_button.config(state="disabled")

    def get_credentials(self):
        creds = None
        if os.path.exists(TOKEN_FILE):
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                self.log("i Refreshing expired credentials...")
                creds.refresh(Request())
            else:
                self.log("i Authentication required. Please login via browser.")
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())
            self.log("✓ Authentication token saved.")
        return creds

    def process_data(self, sheet_id, drive_folder_id, tab_name, name_range, video_id_range, paste_range):
        try:
            creds = self.get_credentials()
            if not creds:
                self.log("X Authentication failed.")
                return

            self.log("✓ Authentication successful.")
            sheets_service = build('sheets', 'v4', credentials=creds)
            drive_service = build('drive', 'v3', credentials=creds)
            self.log("✓ Connected to Google services.")

            def parse_range(range_str):
                match = re.match(r"([A-Z]+)(\d+):[A-Z]*", range_str.strip())
                if not match:
                    raise ValueError(f"Invalid range format: '{range_str}'. Expected format like 'A2:A'.")
                return match.group(1), int(match.group(2))

            paste_col, _ = parse_range(paste_range)
            name_col, name_start_row = parse_range(name_range)
            video_id_col, video_id_start_row = parse_range(video_id_range)

            # Assuming both ranges start from the same row for simplicity
            start_row = name_start_row

            read_ranges = [f"{tab_name}!{name_range}", f"{tab_name}!{video_id_range}"]
            result = sheets_service.spreadsheets().values().batchGet(spreadsheetId=sheet_id, ranges=read_ranges).execute()
            value_ranges = result.get('valueRanges', [])

            if len(value_ranges) < 2:
                self.log(f"X Could not retrieve data from '{tab_name}' for one or more ranges.")
                return

            drive_filenames = value_ranges[0].get('values', [])
            video_ids = value_ranges[1].get('values', [])
            
            drive_filenames = [item[0] for item in drive_filenames if item]
            video_ids = [item[0] for item in video_ids if item]

            if not drive_filenames or not video_ids:
                self.log("X No data found in the specified ranges.")
                return

            num_rows = min(len(drive_filenames), len(video_ids))
            self.log(f"✓ Found {num_rows} rows to process.")
            search_path = os.path.join(os.path.expanduser('~'), 'Downloads')

            for i in range(num_rows):
                if self.cancel_requested.is_set():
                    self.log("! INFO: Process cancelled by user.")
                    break

                current_row_index = start_row + i
                drive_filename = drive_filenames[i]
                video_id = video_ids[i]

                if not drive_filename or not video_id:
                    continue
                
                self.log(f"\n--- Processing row {current_row_index} ({drive_filename}) ---")
                
                self.log(f"  > Searching for file containing video ID: '{video_id}'...")
                local_filepath = find_file(video_id, search_path)
                
                if not local_filepath:
                    self.log(f"  X File containing '{video_id}' not found. Skipping.")
                    continue
                
                self.log(f"  ✓ Found local file: {local_filepath}")
                self.log(f"  > Uploading to Google Drive...")
                file_metadata = {'name': drive_filename, 'parents': [drive_folder_id]}
                media = MediaFileUpload(local_filepath, mimetype='video/mp4', resumable=True)
                file = drive_service.files().create(body=file_metadata, media_body=media, fields='id, webViewLink').execute()
                drive_link = file.get('webViewLink')
                self.log(f"  ✓ Upload complete: {drive_link}")

                update_range = f'{tab_name}!{paste_col}{current_row_index}'
                sheets_service.spreadsheets().values().update(
                    spreadsheetId=sheet_id, range=update_range,
                    valueInputOption='USER_ENTERED', body={'values': [[drive_link]]}
                ).execute()
                self.log("  ✓ Sheet updated successfully.")

                try:
                    os.remove(local_filepath)
                    self.log(f"  ✓ Local file '{os.path.basename(local_filepath)}' deleted.")
                except OSError as e:
                    self.log(f"  X Error deleting file: {e}")

        except HttpError as error:
            self.log(f"\nX An API error occurred: {error}")
        except ValueError as ve:
            self.log(f"\nX Configuration Error: {ve}")
        except Exception as e:
            self.log(f"\nX An unexpected error occurred: {e}")
        finally:
            self.log("\n--- Process Finished ---")
            self.run_button.config(state="normal")
            self.cancel_button.config(state="disabled")

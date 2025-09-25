import os
import threading
import queue
import re
import subprocess
import glob
import tempfile
import tkinter as tk
from tkinter import filedialog
import ttkbootstrap as ttk
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

HOME_DIR = os.path.expanduser('~')
CREDENTIALS_FILE = os.path.join(HOME_DIR, 'Downloads', 'AnyAgent_OAuth_1.json')
TOKEN_FILE = os.path.join(HOME_DIR, 'token.json')
SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']

def extract_id_from_input(text):
    text = text.strip()
    sheet_match = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', text)
    if sheet_match: return sheet_match.group(1)
    drive_match = re.search(r'/folders/([a-zA-Z0-9-_]+)', text)
    if drive_match: return drive_match.group(1)
    return text

class SplitterTab(ttk.Frame):
    def __init__(self, master, log_queue):
        super().__init__(master, padding="10")
        self.log_queue = log_queue
        self.processing_thread = None
        self.cancel_requested = threading.Event()
        self.video_file_path = tk.StringVar()

        controls_frame = ttk.Frame(self)
        controls_frame.pack(side=tk.TOP, fill=tk.X, anchor="n")

        file_frame = ttk.Frame(controls_frame)
        file_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(file_frame, text="Step 1: Select the video file to split").pack(anchor=tk.W)
        self.video_path_entry = ttk.Entry(file_frame, textvariable=self.video_file_path, state="readonly", font=("Helvetica", 12))
        self.video_path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 10))
        self.browse_button = ttk.Button(file_frame, text="Browse...", command=self.select_video_file, bootstyle="secondary")
        self.browse_button.pack(side=tk.RIGHT)

        ttk.Label(controls_frame, text="Step 2: Google Drive Folder URL or ID").pack(fill=tk.X, padx=5, pady=(10, 2))
        self.drive_folder_id_entry = ttk.Entry(controls_frame, font=("Helvetica", 12))
        self.drive_folder_id_entry.pack(fill=tk.X, padx=5, pady=2, ipady=4)

        ttk.Label(controls_frame, text="Step 3: Google Sheet URL or ID").pack(fill=tk.X, padx=5, pady=(10, 2))
        self.sheet_id_entry = ttk.Entry(controls_frame, font=("Helvetica", 12))
        self.sheet_id_entry.pack(fill=tk.X, padx=5, pady=2, ipady=4)

        ttk.Label(controls_frame, text="Step 4: Base name for uploaded files (e.g., 'Meeting_Part_')").pack(fill=tk.X, padx=5, pady=(10, 2))
        self.naming_entry = ttk.Entry(controls_frame, font=("Helvetica", 12))
        self.naming_entry.pack(fill=tk.X, padx=5, pady=2, ipady=4)

        button_frame = ttk.Frame(controls_frame)
        button_frame.pack(fill=tk.X, pady=20)
        self.run_button = ttk.Button(button_frame, text="Start Splitting and Uploading", command=self.start_processing_thread, bootstyle="primary")
        self.run_button.pack(side=tk.LEFT, expand=True, fill=tk.X, ipady=5, padx=(0, 5))
        self.cancel_button = ttk.Button(button_frame, text="Cancel", command=self.request_cancel, bootstyle="danger", state="disabled")
        self.cancel_button.pack(side=tk.RIGHT, expand=True, fill=tk.X, ipady=5, padx=(5, 0))

    def log(self, message):
        self.log_queue.put(message)

    def select_video_file(self):
        path = filedialog.askopenfilename(filetypes=(("Video files", "*.mp4 *.mov"), ("All files", "*.*")))
        if path:
            self.video_file_path.set(path)
            self.log(f"i Selected video: {os.path.basename(path)}")

    def start_processing_thread(self):
        video_path = self.video_file_path.get()
        drive_id = extract_id_from_input(self.drive_folder_id_entry.get())
        sheet_id = extract_id_from_input(self.sheet_id_entry.get())
        base_name = self.naming_entry.get()

        if not all([video_path, drive_id, sheet_id, base_name]):
            self.log("X Error: All fields are required.")
            return

        self.run_button.config(state="disabled")
        self.cancel_button.config(state="normal")
        self.cancel_requested.clear()
        
        self.processing_thread = threading.Thread(
            target=self.process_video, 
            args=(video_path, drive_id, sheet_id, base_name),
            daemon=True
        )
        self.processing_thread.start()

    def request_cancel(self):
        self.log("\n! INFO: Cancellation requested. Process will stop after the current file operation.")
        self.cancel_requested.set()
        self.cancel_button.config(state="disabled")

    def get_credentials(self):
        creds = None
        if os.path.exists(TOKEN_FILE):
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                self.log("i Refreshing credentials...")
                creds.refresh(Request())
            else:
                self.log("i Authentication required. Please login via browser.")
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())
            self.log("✓ Authentication token saved.")
        return creds

    def process_video(self, video_path, drive_id, sheet_id, base_name):
        try:
            creds = self.get_credentials()
            if not creds: return

            self.log("✓ Authentication successful.")
            drive_service = build('drive', 'v3', credentials=creds)
            sheets_service = build('sheets', 'v4', credentials=creds)
            self.log("✓ Connected to Google services.")

            with tempfile.TemporaryDirectory() as temp_dir:
                self.log(f"i Creating temporary directory: {temp_dir}")
                self.log("i Splitting video into 1-minute segments using FFmpeg...")
                
                output_pattern = os.path.join(temp_dir, f"{base_name}%03d.mp4")
                command = ['ffmpeg', '-i', video_path, '-c', 'copy', '-map', '0', '-segment_time', '00:01:00', '-f', 'segment', '-reset_timestamps', '1', output_pattern]
                
                process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                _, stderr = process.communicate()
                if process.returncode != 0:
                    self.log(f"X FFmpeg error:\n{stderr}")
                    return

                split_files = sorted(glob.glob(os.path.join(temp_dir, f"{base_name}*.mp4")))
                if not split_files:
                    self.log("X Video splitting failed. No segments were created.")
                    return
                
                self.log(f"✓ Video successfully split into {len(split_files)} segments.")

                drive_links = []
                for i, file_path in enumerate(split_files):
                    if self.cancel_requested.is_set():
                        self.log("! INFO: Process cancelled by user.")
                        break
                    
                    file_name = os.path.basename(file_path)
                    self.log(f"\n--- Uploading segment {i+1}/{len(split_files)}: {file_name} ---")
                    
                    file_metadata = {'name': file_name, 'parents': [drive_id]}
                    media = MediaFileUpload(file_path, mimetype='video/mp4', resumable=True)
                    file = drive_service.files().create(body=file_metadata, media_body=media, fields='id, webViewLink').execute()
                    drive_link = file.get('webViewLink')
                    drive_links.append([drive_link])
                    self.log(f"  ✓ Upload complete: {drive_link}")

                if drive_links:
                    self.log("\n--- Writing links to Google Sheet ---")
                    body = {'values': drive_links}
                    sheets_service.spreadsheets().values().update(
                        spreadsheetId=sheet_id, range='RawData!B2',
                        valueInputOption='USER_ENTERED', body=body
                    ).execute()
                    self.log(f"✓ Successfully wrote {len(drive_links)} links to the sheet.")

        except HttpError as error:
            self.log(f"\nX An API error occurred: {error}")
        except Exception as e:
            self.log(f"\nX An unexpected error occurred: {e}")
        finally:
            self.log("\n--- Process Finished ---")
            self.run_button.config(state="normal")
            self.cancel_button.config(state="disabled")
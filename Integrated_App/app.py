import os
import queue
import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledText

# --- 各機能タブのUIクラスをインポート ---
from src.tab_uploader import UploaderTab
from src.tab_splitter import SplitterTab

class MainApplication(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding="10")
        self.master = master
        self.pack(fill=BOTH, expand=YES)

        self.log_queue = queue.Queue()

        self.paned_window = ttk.PanedWindow(self, orient=VERTICAL)
        self.paned_window.pack(fill=BOTH, expand=YES)

        self.notebook = ttk.Notebook(self.paned_window)
        self.paned_window.add(self.notebook, weight=7)

        # README記載のTkinter描画バグ回避策
        self.notebook.bind("<<NotebookTabChanged>>",
                           lambda e: e.widget.after_idle(e.widget.update_idletasks))

        log_frame = ttk.Labelframe(self.paned_window, text="Logs", padding=10)
        self.paned_window.add(log_frame, weight=1)
        
        self.log_area = ScrolledText(log_frame, wrap=tk.WORD, autohide=True, font=("Helvetica", 10))
        self.log_area.pack(fill=BOTH, expand=YES)
        self.log_area.text.configure(state="disabled")

        self.uploader_tab = UploaderTab(self.notebook, self.log_queue)
        self.splitter_tab = SplitterTab(self.notebook, self.log_queue)
        
        self.notebook.add(self.uploader_tab, text="  Google Drive Uploader  ")
        self.notebook.add(self.splitter_tab, text="  Video Splitter  ")

        self.master.protocol("WM_DELETE_WINDOW", self.on_close)
        self.process_log_queue()

    def process_log_queue(self):
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log_area.text.configure(state="normal")
                self.log_area.insert(tk.END, str(message) + "\n")
                self.log_area.see(tk.END)
                self.log_area.text.configure(state="disabled")
        except queue.Empty:
            pass
        finally:
            self.master.after(100, self.process_log_queue)

    def on_close(self):
        print("Application closing...")
        self.master.destroy()

if __name__ == "__main__":
    # Tkinterの非推奨警告を抑制
    os.environ['TK_SILENCE_DEPRECATION'] = "1"
    
    root = ttk.Window(
        title="Swiss Army Knife - All-in-One Tool",
        themename="litera",
        size=(900, 700),
        position=(100, 100),
        minsize=(700, 500)
    )
    root.app = MainApplication(root)
    root.mainloop()
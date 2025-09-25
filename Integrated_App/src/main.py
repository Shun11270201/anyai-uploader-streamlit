import typer
import logging
import re
from pathlib import Path
from datetime import datetime
from typing_extensions import Annotated

# --- プロジェクト内のモジュールをインポート ---
from logger import setup_logger
from gsheet_fetcher import fetch_video_ids
from url_normalizer import normalize_urls
from downloader import download_videos

# --- アプリケーションのインスタンスを作成 ---
app = typer.Typer(no_args_is_help=True, add_completion=False)

def extract_sheet_id(text: str) -> str:
    """入力された文字列（URLまたはID）からSheetIDを抽出する"""
    text = text.strip()
    match = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', text)
    if match:
        return match.group(1)
    return text

# --- CLIコマンドの定義 ---
@app.command()
def run(
    sheet: Annotated[str, typer.Option(
        "--sheet",
        help="Google Sheet ID or URL.",
        rich_help_panel="Required"
    )],
    range: Annotated[str, typer.Option(
        "--range",
        help="The A1 notation of the range to retrieve (e.g., 'RawData!A2:A').",
        rich_help_panel="Tuning"
    )] = "RawData!A2:A",
    out: Annotated[Path, typer.Option(
        "--out",
        help="The root directory for saving downloaded files.",
        rich_help_panel="Tuning"
    )] = Path.home() / "Downloads" / "tiktok",
    threads: Annotated[int, typer.Option(
        "--threads",
        help="Number of concurrent download threads.",
        rich_help_panel="Tuning"
    )] = 10,
    max_retries: Annotated[int, typer.Option(
        "--max-retries",
        help="Maximum number of retries for a failed download.",
        rich_help_panel="Tuning"
    )] = 5,
    proxy: Annotated[str, typer.Option(
        "--proxy",
        help="SOCKS5/HTTP proxy for yt-dlp (e.g., 'socks5://127.0.0.1:9050').",
        rich_help_panel="Advanced"
    )] = None,
    no_archive: Annotated[bool, typer.Option(
        "--no-archive",
        help="Ignore the download archive and re-download all videos.",
        rich_help_panel="Advanced"
    )] = False,
):
    """
    TikTok Bulk Downloader from Google Sheets.
    """
    # --- 0. ロガーの設定 ---
    project_root = Path(__file__).parent.parent
    setup_logger(log_dir=project_root / "logs")
    
    logging.info("--- TikTok Bulk Downloader ---")
    
    sheet_id = extract_sheet_id(sheet)
    logging.info(f"Extracted Sheet ID: {sheet_id}")

    # --- 1. Google Sheetからデータを取得 ---
    logging.info("Step 1: Fetching video list from Google Sheet...")
    raw_ids = fetch_video_ids(sheet_id=sheet_id, sheet_range=range)
    
    if raw_ids is None:
        logging.critical("Failed to fetch data from Google Sheet. Please check credentials and Sheet ID.")
        raise typer.Exit(code=1)
    
    if not raw_ids:
        logging.warning("No video IDs found in the specified range.")
        raise typer.Exit()
        
    logging.info(f"Found {len(raw_ids)} entries.")

    # --- 2. URLを正規化 ---
    logging.info("Step 2: Normalizing URLs...")
    normalized_urls = normalize_urls(raw_list=raw_ids)

    if not normalized_urls:
        logging.warning("No valid URLs or Video IDs found after normalization.")
        raise typer.Exit()

    logging.info(f"Found {len(normalized_urls)} unique and valid URLs to download.")
    
    # --- 3. ダウンロード処理 ---
    logging.info("Step 3: Starting download process...")
    failed_urls = download_videos(
        urls=normalized_urls,
        output_root=out,
        threads=threads,
        max_retries=max_retries,
        proxy=proxy,
        no_archive=no_archive
    )

    # --- 4. 結果の報告 ---
    logging.info("--- Download process finished ---")
    success_count = len(normalized_urls) - len(failed_urls)
    logging.info(f"Successfully processed: {success_count}")
    logging.info(f"Failed to download: {len(failed_urls)}")

    if failed_urls:
        date_str = datetime.now().strftime("%Y-%m-%d")
        failed_log_file = project_root / f"failed_{date_str}.txt"
        with open(failed_log_file, "w", encoding="utf-8") as f:
            for url in failed_urls:
                f.write(f"{url}\n")
        logging.warning(f"A list of failed URLs has been saved to: {failed_log_file}")

    logging.info("--- Application finished ---")


if __name__ == "__main__":
    app()

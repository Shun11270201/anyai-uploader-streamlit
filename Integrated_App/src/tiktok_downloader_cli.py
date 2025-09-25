
import argparse
import logging
from pathlib import Path
import sys

# --- パスハック ---
# PyInstallerでバンドルされた場合、srcディレクトリがルートに来るため、
# モジュールを正しく見つけられるようにパスを追加する
if getattr(sys, 'frozen', False):
    # バンドル実行時は、_MEIPASSがルートになり、その中にsrcがあるので
    # sys.pathを追加する必要はない（PyInstallerが自動で解決するはず）
    pass
else:
    # スクリプトとして直接実行する場合、親ディレクトリをパスに追加して
    # from src.downloaderなどを解決できるようにする
    sys.path.append(str(Path(__file__).parent.parent))


from src.gsheet_fetcher import fetch_video_ids
from src.downloader import download_videos
from src.url_normalizer import normalize_urls

# --- ロギング設定 ---
# ロガーは呼び出し元(app.py)で設定されるので、ここでは設定しない
# logging.basicConfig(...)

def main(argv=None):
    parser = argparse.ArgumentParser(description="TikTok Downloader CLI")
    parser.add_argument("--sheet", required=True, help="Google Sheet ID")
    parser.add_argument("--range", default="Sheet1!A:A", help="Sheet range (e.g., 'Sheet1!A:A')")
    parser.add_argument("--output", default=str(Path.home() / "Downloads" / "TikTok"), help="Output directory")
    parser.add_argument("--threads", type=int, default=4, help="Number of download threads")
    parser.add_argument("--retries", type=int, default=3, help="Max retries for downloads")
    parser.add_argument("--proxy", help="Proxy server URL")
    parser.add_argument("--no-archive", action="store_true", help="Disable download archive")
    
    args = parser.parse_args(argv)

    logging.info("--- Starting TikTok Download Process ---")
    
    # 1. Google SheetからIDを取得
    logging.info(f"Fetching video IDs from sheet '{args.sheet}' range '{args.range}'...")
    video_ids = fetch_video_ids(args.sheet, args.range)
    
    if video_ids is None:
        logging.error("Failed to fetch video IDs. Exiting.")
        return
    if not video_ids:
        logging.info("No video IDs found in the sheet. Exiting.")
        return
        
    logging.info(f"Found {len(video_ids)} video IDs.")

    # 2. URLを正規化
    urls = normalize_urls(video_ids)
    
    # 3. 動画をダウンロード
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)
    
    logging.info(f"Starting download of {len(urls)} videos...")
    failed_urls = download_videos(
        urls=urls,
        output_root=output_path,
        threads=args.threads,
        max_retries=args.retries,
        proxy=args.proxy,
        no_archive=args.no_archive,
    )
    
    # 4. 結果を報告
    if failed_urls:
        logging.warning(f"--- {len(failed_urls)} video(s) failed to download ---")
        for url in failed_urls:
            logging.warning(f"- {url}")
    else:
        logging.info("✓ All videos downloaded successfully!")
        
    logging.info("--- TikTok Download Process Finished ---")

if __name__ == "__main__":
    # このスクリプトが直接実行された場合のための設定
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
    )
    main()

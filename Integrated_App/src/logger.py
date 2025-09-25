
import logging
import sys
from pathlib import Path
from datetime import datetime

def setup_logger(log_dir: Path):
    """
    アプリケーションのロガーを設定する。

    - ファイルにはDEBUGレベル以上の詳細なログを出力。
    - コンソールにはINFOレベル以上の簡潔なログを出力。
    """
    # ログディレクトリを作成
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # ログファイル名（YYYY-MM-DD.log）
    log_file = log_dir / f"{datetime.now().strftime('%Y-%m-%d')}.log"

    # ルートロガーを取得
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG) # ロガー自体のレベルは最も低く設定

    # --- フォーマッターの定義 ---
    # ファイル用フォーマッター（詳細）
    file_formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s"
    )
    # コンソール用フォーマッター（簡潔）
    console_formatter = logging.Formatter("%(levelname)s: %(message)s")

    # --- ファイルハンドラーの設定 ---
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)

    # --- コンソールハンドラーの設定 ---
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)

    # --- ロガーにハンドラーを追加 ---
    # 既存のハンドラーをクリアしてから追加（重複防止）
    if logger.hasHandlers():
        logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


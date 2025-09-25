# AnyAIDashboard_Uploader: 統合プロダクティビティツール v1.0

## 1. For Product Managers: プロジェクト概要

### 1.1 目的とビジョン

このアプリケーションは、これまで手動で行われていた3つの異なるワークフロー（ファイルアップロード、動画分割、データ収集）を、単一の直感的なデスクトップアプリケーションに統合し、生産性を飛躍的に向上させることを目的としています。

将来的には、各機能のさらなる自動化や、新しいツールをタブとして追加できる拡張性の高いプラットフォームとなることを目指します。

### 1.2 機能一覧

本アプリケーションは、以下の3つのコア機能を提供します。

| タブ名                    | 機能概要                                                                                             | 
| ------------------------- | ---------------------------------------------------------------------------------------------------- | 
| **Google Drive Uploader** | Google Sheetからファイル名とVideoIDを読み取り、ローカルにある該当動画ファイルをGoogle Driveにアップロードし、そのリンクをSheetに書き戻します。 | 
| **Video Splitter**        | ローカルの長大な動画ファイルを1分ごとに分割し、命名規則に従ってGoogle Driveにアップロード。そのリンクをGoogle Sheetに一覧化します。 | 
| **TikTok Downloader**     | Google SheetからTikTokのURLリストを読み取り、`yt-dlp`を使ってローカルに一括ダウンロードします。                               | 

### 1.3 アプリケーションアーキテクチャ

```
┌───────────────────────────────────────────────┐
│           AnyAIDashboard_Uploader.app         │
│ (Python, Tkinter, ttkbootstrap)               │
├───────────────────────────────────────────────┤
│ ┌───────────┬───────────┬───────────┐         │
│ │ Uploader  │ Splitter  │ Downloader│ (Tabs)  │
│ └───────────┴───────────┴───────────┘         │
├───────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────┐ │
│ │ [        Active Tab's UI Area         ]   │ │
│ │ (e.g., Uploader's input fields & buttons) │ │
│ └───────────────────────────────────────────┘ │
├───────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────┐ │
│ │ [           Shared Log Area             ]   │ │
│ └───────────────────────────────────────────┘ │
└───────────────────────────────────────────────┘
       │
       ├─ (1) Google API (OAuth 2.0) ─▶ Google Drive & Sheets
       │
       ├─ (2) Local Filesystem ───────▶ User's Video Files
       │
       └─ (3) Subprocess Call ────────▶ FFmpeg & yt-dlp (CLI Tools)
```

---

## 2. For Engineers: 開発・運用ガイド

### 2.1 セットアップ手順

1.  **リポジトリのクローン:** 
    ```bash
    git clone <repository_url>
    cd AnyAIDashboard_Uploader_v1.0
    ```

2.  **Python環境の確認:** 
    本アプリケーションは **python.org公式のPython 3.12 (universal2)** で開発・テストされています。macOS標準のPythonではGUIが正常に描画されないため、必ず公式版を使用してください。

3.  **外部ツールのインストール (必須):** 
    `Video Splitter`と`TikTok Downloader`は、外部のCLIツールに依存しています。Homebrewでインストールしてください。
    ```bash
    brew install ffmpeg
    brew install yt-dlp
    ```

4.  **Python依存ライブラリのインストール:** 
    ```bash
    python3 -m pip install -r requirements.txt
    ```

5.  **Google API認証情報の設定:** 
    *   Google Cloud Platformで**デスクトップアプリ用**の「OAuth 2.0 クライアントID」を作成します。
    *   ダウンロードしたJSONファイルを、`Downloads`フォルダに`AnyAgent_OAuth_1.json`という名前で配置してください。
    *   **注意:** このファイルパスは現在ソースコードにハードコーディングされています。将来的には設定ファイルなどで管理するのが望ましいです。

### 2.2 ローカルでの実行

プロジェクトのルートディレクトリから、以下のコマンドでアプリケーションを起動します。

```bash
python3 Integrated_App/app.py
```

初回実行時には、ブラウザが起動しGoogleアカウントへのアクセス許可を求める認証フローが発生します。

### 2.3 macOSアプリケーションのビルド方法

本番用の`.app`ファイルをビルドするには`pyinstaller`を使用します。

1.  **pyinstallerのインストール:** 
    ```bash
    python3 -m pip install pyinstaller
    ```

2.  **ビルドコマンドの実行:** 
    プロジェクトのルートディレクトリで、以下のコマンドを実行します。
    ```bash
    pyinstaller --name "AnyAIDashboard_Uploader" \
                --windowed \
                --add-data "Downloads/AnyAgent_OAuth_1.json:." \
                --add-data "tiktok_downloader/src:src" \
                --icon "AnyAgentIcon.icns" \
                Integrated_App/app.py
    ```
    成功すると、`dist`ディレクトリ内に`AnyAIDashboard_Uploader.app`が生成されます。

### 2.4 開発上の重要事項と注意点 (ハマりどころ)

このプロジェクトの開発過程で、いくつかのmacOS特有の問題に直面しました。同様の問題で時間を無駄にしないよう、ここに記録します。

*   **最重要：macOSのTkinter描画バグ:** 
    *   **症状:** `ttk.Notebook`（タブUI）を使用すると、タブの中身が描画されず真っ白になる。
    *   **原因:** macOS版Tk 8.6.14以前の既知のバグ。
    *   **対策:** `app.py`に実装されている以下の**暫定回避策**が必須です。タブ切り替えイベントをフックし、UIの再描画を強制しています。
        ```python
        self.notebook.bind("<<NotebookTabChanged>>",
                           lambda e: e.widget.after_idle(e.widget.update_idletasks))
        ```

*   **SSL証明書問題:** 
    *   **症状:** `yt-dlp`実行時に`[SSL: CERTIFICATE_VERIFY_FAILED]`エラーが発生する。
    *   **原因:** python.org版Pythonが、システムのルート証明書をデフォルトで見つけられないため。
    *   **対策:** Pythonのインストールディレクトリにある`Install Certificates.command`を一度実行する必要があります。

*   **キーチェーンアクセス許可:** 
    *   **症状:** `yt-dlp`がChromeのCookieを読み取ろうとする際、macOSがパスワードを要求するダイアログを表示する。
    *   **対策:** これは正常なセキュリティ機能です。ユーザーに**Macのログインパスワード**を入力し、「常に許可」を選択するよう案内してください。

*   **`yt-dlp`のダウンロードアーカイブ:** 
    *   **症状:** 一度処理したURLは、`~/.yt-dlp-archive/tiktok.txt`に記録され、デフォルトでは再ダウンロードされない。フォーマット指定ミスなどで再実行したい場合に問題となる。
    *   **対策:** `tiktok_downloader/src/main.py`に`--no-archive`オプションを実装済み。将来的にはGUIからこのオプションを制御できるようにするのが望ましい。

---
v1.0 (2025-08-05)

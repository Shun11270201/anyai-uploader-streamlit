# AnyAI Dashboard Uploader – Streamlit

このフォルダに Streamlit UI を追加しました。ローカルでの OAuth またはサービスアカウントでの実行に対応します。

## 1) ローカル実行（最短）

```bash
cd AnyAIDashboard_Uploader_v1.0
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 認証ファイルを準備
# - OAuth: ~/Downloads/AnyAgent_OAuth_1.json（または画面からアップロード）
# - token.json は初回ログイン後に ~ に保存

streamlit run streamlit_app.py
```

ブラウザで `http://localhost:8501` を開き、シート/フォルダのURLまたはIDを入力して「処理を実行」を押します。

## 2) Streamlit Community Cloud で公開

1. このフォルダをリポジトリとして GitHub にプッシュ（または親リポジトリの該当サブディレクトリを指定）
2. Streamlit Cloud で New app → リポジトリとブランチを選択 → Main file path に `AnyAIDashboard_Uploader_v1.0/streamlit_app.py`
3. Secrets にサービスアカウントJSONを設定（推奨）

```toml
# Streamlit Cloud の Secrets (Settings → Secrets)
[gcp_service_account]
# ここにサービスアカウントJSONの中身をそのまま貼り付け
```

4. Google Drive のアップロード先フォルダと Google Sheet を、サービスアカウントのメールアドレスに共有しておく

注意: OAuth の `run_local_server` は Cloud 環境では使えないため、Cloud ではサービスアカウントを使ってください。

## 3) 動画分割（Splitter）について

Streamlit 版ではまず Uploader のみ提供しています。Splitter は FFmpeg が必要で、Cloud では動作制約があるため、ローカル実行での提供を推奨します（将来対応可）。


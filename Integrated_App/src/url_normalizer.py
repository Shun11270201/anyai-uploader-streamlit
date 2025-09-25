from typing import List

def normalize_urls(video_ids: List[str]) -> List[str]:
    """
    様々な形式のIDやURLを、yt-dlpが認識できる
    完全なTikTokのURL形式に正規化する。
    """
    normalized = []
    for item in video_ids:
        item = item.strip()
        if not item:
            continue
        
        # すでに完全なURL形式の場合
        if "tiktok.com" in item:
            normalized.append(item)
        # 数字のみのIDの場合
        elif item.isdigit():
            normalized.append(f"https://www.tiktok.com/@placeholder/video/{item}")
        # 不明な形式は一旦そのまま追加（yt-dlpが解決できるかもしれない）
        else:
            normalized.append(item)
            
    return normalized
import os
import re
import sys
import json
import requests

WORK_DIR = "work"
os.makedirs(WORK_DIR, exist_ok=True)


def normalize_youtube_url(url: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url)
    if m:
        return f"https://www.youtube.com/watch?v={m.group(1)}"
    return url.strip()


def main():
    if len(sys.argv) < 2:
        print("Usage: python 1_get_transcript.py <YOUTUBE_URL>")
        sys.exit(1)

    raw_url = sys.argv[1].strip()
    clean_url = normalize_youtube_url(raw_url)
    title = ""

    # Lấy tiêu đề qua oEmbed công khai (không bị YouTube chặn bot)
    try:
        r = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": clean_url, "format": "json"},
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json()
            title = f"{data.get('title', '')} - {data.get('author_name', '')}".strip(" -")
    except Exception as e:
        print(f"[Step 1] Không lấy được oEmbed ({e}), bỏ qua.")

    out_path = os.path.join(WORK_DIR, "transcript.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"YOUTUBE_DIRECT_URL:{clean_url}\nTITLE:{title}\n")

    print(f"[Step 1] Hoàn tất! Đã chuẩn bị link cho Gemini xem trực tiếp: {clean_url}")


if __name__ == "__main__":
    main()

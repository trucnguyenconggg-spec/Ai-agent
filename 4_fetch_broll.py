import os
import json
import subprocess
import requests

WORK_DIR = "work"
BROLL_DIR = os.path.join(WORK_DIR, "broll")
TIMELINE_PATH = os.path.join(WORK_DIR, "timeline.json")
os.makedirs(BROLL_DIR, exist_ok=True)


def create_fallback_clip(out_path: str, duration: float, color_hex: str = "#111827"):
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"color=c={color_hex}:s=1080x1920:d={max(duration + 1.0, 4.0)}:r=30",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", out_path,
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def pick_best_pixabay_stream(videos_dict: dict):
    for quality in ("medium", "large", "small", "tiny"):
        info = videos_dict.get(quality) or {}
        url = info.get("url", "").strip()
        if url:
            return url, info.get("width") or 0, info.get("height") or 0
    return None, 0, 0


def search_pixabay_video(api_key: str, query: str, used_ids: set):
    try:
        resp = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": api_key, "q": query[:95], "per_page": 12, "safesearch": "true", "video_type": "all"},
            timeout=20,
        )
        if resp.status_code != 200:
            return None, None
        hits = resp.json().get("hits", [])
    except Exception:
        return None, None

    candidates = []
    for hit in hits:
        vid = hit.get("id")
        if vid in used_ids:
            continue
        link, w, h = pick_best_pixabay_stream(hit.get("videos", {}))
        if link:
            candidates.append((h > w, vid, link))
    if not candidates:
        return None, None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def download_file(url: str, out_path: str):
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)


def main():
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline = json.load(f)

    fallback_keywords = ["city night", "office laptop", "abstract lights", "nature ocean", "modern building", "coffee cup"]
    fallback_colors = ["#0F172A", "#1E1B4B", "#172554", "#064E3B", "#27272A"]
    used_ids = set()

    for idx, item in enumerate(timeline):
        sid = item["id"]
        kw = item.get("visual_keyword", "abstract").strip()
        out_path = os.path.join(BROLL_DIR, f"scene_{sid}.mp4")
        downloaded = False

        if api_key:
            vid, link = search_pixabay_video(api_key, kw, used_ids)
            if not link and " " in kw:
                vid, link = search_pixabay_video(api_key, kw.split()[0], used_ids)
            if not link:
                vid, link = search_pixabay_video(api_key, fallback_keywords[idx % len(fallback_keywords)], used_ids)
            if link:
                try:
                    print(f"[Step 4] Tải B-roll Pixabay cảnh {sid} ({kw})...")
                    download_file(link, out_path)
                    used_ids.add(vid)
                    downloaded = True
                except Exception as e:
                    print(f"[Step 4] Lỗi tải cảnh {sid}: {e}")

        if not downloaded:
            create_fallback_clip(out_path, item["duration"], fallback_colors[idx % len(fallback_colors)])
        item["broll_path"] = out_path

    with open(TIMELINE_PATH, "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print("[Step 4] Hoàn tất tải B-roll!")


if __name__ == "__main__":
    main()

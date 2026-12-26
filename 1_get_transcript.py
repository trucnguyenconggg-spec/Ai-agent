import os
import re
import sys
import glob
import json
import subprocess

WORK_DIR = "work"
os.makedirs(WORK_DIR, exist_ok=True)


def clean_vtt(vtt_text: str) -> str:
    lines = vtt_text.splitlines()
    cleaned, last_line = [], ""
    for line in lines:
        line = line.strip()
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in line:
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if not line or line == last_line:
            continue
        cleaned.append(line)
        last_line = line
    return " ".join(cleaned)


def main():
    if len(sys.argv) < 2:
        print("Usage: python 1_get_transcript.py <YOUTUBE_URL>")
        sys.exit(1)

    url = sys.argv[1].strip()
    out_template = os.path.join(WORK_DIR, "raw_sub")
    for old in glob.glob(os.path.join(WORK_DIR, "raw_sub*")):
        os.remove(old)

    base_flags = [
        "yt-dlp",
        "--js-runtimes", "node",
        "--extractor-args", "youtube:player_client=android,web",
        "--no-warnings",
    ]

    cmd = base_flags + [
        "--skip-download",
        "--write-sub",
        "--write-auto-sub",
        "--sub-lang", "vi,vi-orig,en,en-orig",
        "--sub-format", "vtt",
        "--output", out_template,
        url,
    ]
    print(f"[Step 1] Đang trích xuất phụ đề từ: {url}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    vtt_files = sorted(glob.glob(os.path.join(WORK_DIR, "raw_sub*.vtt")))
    transcript = ""

    if vtt_files:
        chosen = next((f for f in vtt_files if ".vi" in f), vtt_files[0])
        print(f"[Step 1] Đã tải phụ đề: {chosen}")
        with open(chosen, "r", encoding="utf-8") as f:
            transcript = clean_vtt(f.read())
    else:
        print("[Step 1] Không tải được phụ đề, chuyển sang lấy tiêu đề & mô tả video...")
        info_cmd = base_flags + ["--skip-download", "--dump-json", url]
        info_res = subprocess.run(info_cmd, capture_output=True, text=True)
        if info_res.returncode == 0 and info_res.stdout.strip():
            data = json.loads(info_res.stdout.splitlines()[0])
            title = data.get("title", "")
            desc = data.get("description", "")
            transcript = f"Tiêu đề video: {title}\n\nNội dung mô tả:\n{desc}".strip()

    if len(transcript) < 30:
        print("Chi tiết lỗi yt-dlp:", result.stderr)
        raise RuntimeError(
            "YouTube đang chặn tải dữ liệu hoặc video này không có phụ đề/mô tả. Hãy thử 1 link YouTube khác có nói chuyện/phụ đề."
        )

    out_path = os.path.join(WORK_DIR, "transcript.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(transcript)
    print(f"[Step 1] Hoàn tất! Đã lưu {len(transcript)} ký tự.")


if __name__ == "__main__":
    main()

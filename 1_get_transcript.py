import os
import re
import sys
import glob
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

    cmd = [
        "yt-dlp",
        "--skip-download",
        "--write-sub",
        "--write-auto-sub",
        "--sub-lang", "vi,en",
        "--sub-format", "vtt",
        "--output", out_template,
        url,
    ]
    print(f"[Step 1] Đang trích xuất phụ đề từ: {url}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    vtt_files = sorted(glob.glob(os.path.join(WORK_DIR, "raw_sub*.vtt")))
    if not vtt_files:
        print("Lỗi yt-dlp:", result.stderr)
        raise RuntimeError("Không tìm thấy phụ đề (vi/en) cho video này.")

    chosen = next((f for f in vtt_files if ".vi." in f), vtt_files[0])
    with open(chosen, "r", encoding="utf-8") as f:
        transcript = clean_vtt(f.read())

    if len(transcript) < 50:
        raise RuntimeError("Nội dung phụ đề quá ngắn để tạo kịch bản.")

    out_path = os.path.join(WORK_DIR, "transcript.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(transcript)
    print(f"[Step 1] Hoàn tất! Đã lưu {len(transcript)} ký tự.")


if __name__ == "__main__":
    main()

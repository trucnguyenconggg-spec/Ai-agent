import os
import json
import requests

FINAL_VIDEO = os.path.join("output", "final_9x16.mp4")
SCRIPT_PATH = os.path.join("work", "script.json")


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    caption = "Video ngắn Pro (9:16) đã dựng xong!"
    if os.path.exists(SCRIPT_PATH):
        with open(SCRIPT_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            caption = f"{data.get('title', '')}\n\n{data.get('caption', '')}"[:1000]
    with open(FINAL_VIDEO, "rb") as vf:
        requests.post(f"https://api.telegram.org/bot{token}/sendVideo", data={"chat_id": chat_id, "caption": caption}, files={"video": vf}, timeout=120).raise_for_status()
    print("[Step 6] Đã gửi video qua Telegram!")


if __name__ == "__main__":
    main()

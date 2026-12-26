import os
import json
from typing import List, Literal
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

WORK_DIR = "work"
TRANSCRIPT_PATH = os.path.join(WORK_DIR, "transcript.txt")
SCRIPT_PATH = os.path.join(WORK_DIR, "script.json")

LayoutType = Literal["fullscreen_zoom", "framed_card", "cinematic_bars", "quote_spotlight", "split_accent"]
TextThemeType = Literal["hook_gold", "cyan_tech", "coral_alert", "mint_tip", "purple_story", "warm_cta"]
SfxType = Literal["boom", "whoosh", "ding", "pop", "riser", "chime"]


class Scene(BaseModel):
    id: int = Field(description="Số thứ tự cảnh, bắt đầu từ 1")
    voice_text: str = Field(description="Lời thoại tiếng Việt tự nhiên cho cảnh này (1-2 câu ngắn)")
    visual_keyword: str = Field(description="Từ khóa tiếng Anh ngắn (1-3 từ) để tìm video B-roll trên Pixabay")
    badge_text: str = Field(description="Nhãn ngắn ở góc trên (2-3 từ viết hoa)")
    overlay_text: str = Field(description="Tiêu đề ngắn nhấn mạnh trên màn hình (tối đa 5 từ, viết hoa) hoặc để trống")
    highlight_word: str = Field(description="1-2 từ khóa đắt giá nhất có trong voice_text để tô màu nổi bật")
    layout: LayoutType = Field(description="Kiểu bố cục hình ảnh, xoay vòng đa dạng giữa các cảnh")
    text_theme: TextThemeType = Field(description="Bảng màu chữ, thay đổi linh hoạt theo cảm xúc cảnh")
    sfx: SfxType = Field(description="Hiệu ứng âm thanh đầu cảnh")


class ShortScript(BaseModel):
    title: str = Field(description="Tiêu đề ngắn gọn, thu hút")
    caption: str = Field(description="Caption đăng TikTok/Reels/Shorts kèm 3-5 hashtag")
    scenes: List[Scene] = Field(description="Danh sách 6 đến 8 cảnh, tổng 45-60 giây")


STYLE_PROMPTS = {
    "analysis": "Phong cách phân tích sắc sảo, chia sẻ góc nhìn giá trị, thực tế, dễ hiểu.",
    "storytelling": "Phong cách kể chuyện cuốn hút, gần gũi, tạo cảm xúc và sự tò mò.",
    "facts": "Phong cách chia sẻ sự thật thú vị, nhịp nhanh, gãy gọn, đi thẳng vào trọng tâm.",
}


def ensure_visual_variety(script_data: dict) -> dict:
    layouts = ["fullscreen_zoom", "framed_card", "cinematic_bars", "quote_spotlight", "split_accent"]
    themes = ["hook_gold", "cyan_tech", "coral_alert", "mint_tip", "purple_story", "warm_cta"]
    scenes = script_data.get("scenes", [])
    prev_layout = prev_theme = None
    for idx, sc in enumerate(scenes):
        if sc.get("layout") == prev_layout:
            sc["layout"] = layouts[(idx + 1) % len(layouts)]
        if sc.get("text_theme") == prev_theme:
            sc["text_theme"] = themes[(idx + 1) % len(themes)]
        if idx == 0:
            sc["sfx"], sc["text_theme"] = "boom", "hook_gold"
        elif idx == len(scenes) - 1:
            sc["sfx"], sc["text_theme"] = "chime", "warm_cta"
        prev_layout, prev_theme = sc["layout"], sc["text_theme"]
    return script_data


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Thiếu biến môi trường GEMINI_API_KEY.")

    model_id = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    style_desc = STYLE_PROMPTS.get(os.environ.get("SCRIPT_STYLE", "analysis").strip(), STYLE_PROMPTS["analysis"])

    with open(TRANSCRIPT_PATH, "r", encoding="utf-8") as f:
        transcript_excerpt = f.read()[:35000]

    prompt = f"""Bạn là đạo diễn & biên kịch video ngắn chuyên nghiệp (TikTok, Reels, YouTube Shorts).
Dưới đây là nội dung văn bản (transcript) từ một video dài:

---
{transcript_excerpt}
---

NHIỆM VỤ:
1. Chọn 1 ý đắt giá, thú vị nhất trong nội dung trên.
2. Viết lại thành kịch bản video ngắn HOÀN TOÀN MỚI bằng tiếng Việt (an toàn bản quyền, không sao chép nguyên văn).
3. {style_desc}
4. Gồm 6 đến 8 cảnh, tổng 120–150 từ tiếng Việt (45–60 giây đọc):
   - Cảnh 1 (Hook 3 giây): Mở đầu cực mạnh -> `text_theme: hook_gold`, `sfx: boom`.
   - Các cảnh giữa: Đổi `layout` và `text_theme` liên tục để không bị một màu.
   - Cảnh cuối (CTA): Kết luận gọn + kêu gọi tương tác -> `text_theme: warm_cta`, `sfx: chime`.
5. `visual_keyword` bằng TIẾNG ANH ngắn gọn (1-3 từ phổ thông) để tìm clip trên Pixabay.
6. `highlight_word` là 1-2 từ khóa xuất hiện ngay trong `voice_text`.
"""

    print(f"[Step 2] Đang gọi Gemini API ({model_id})...")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_id,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ShortScript,
            temperature=0.75,
        ),
    )

    script_data = ensure_visual_variety(json.loads(response.text))
    with open(SCRIPT_PATH, "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)
    print(f"[Step 2] Hoàn tất! Tiêu đề: {script_data.get('title')}")


if __name__ == "__main__":
    main()

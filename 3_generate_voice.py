import os
import re
import json
import wave
import asyncio
import subprocess
import edge_tts

WORK_DIR = "work"
AUDIO_DIR = os.path.join(WORK_DIR, "audio")
SCRIPT_PATH = os.path.join(WORK_DIR, "script.json")
TIMELINE_PATH = os.path.join(WORK_DIR, "timeline.json")
SUB_PATH = os.path.join(WORK_DIR, "subtitles.ass")

os.makedirs(AUDIO_DIR, exist_ok=True)

THEME_CONFIG = {
    "hook_gold": {"sub_style": "SubGold", "active_color": "&H0000D7FF&", "keyword_color": "&H003B82FF&", "hook_style": "HookGold", "badge_style": "BadgeGold"},
    "cyan_tech": {"sub_style": "SubCyan", "active_color": "&H00FFF000&", "keyword_color": "&H007DFF00&", "hook_style": "HookCyan", "badge_style": "BadgeCyan"},
    "coral_alert": {"sub_style": "SubCoral", "active_color": "&H006B6BFF&", "keyword_color": "&H0000D7FF&", "hook_style": "HookCoral", "badge_style": "BadgeCoral"},
    "mint_tip": {"sub_style": "SubMint", "active_color": "&H0099FF66&", "keyword_color": "&H00FFFF66&", "hook_style": "HookMint", "badge_style": "BadgeMint"},
    "purple_story": {"sub_style": "SubPurple", "active_color": "&H00FF99CC&", "keyword_color": "&H0000E5FF&", "hook_style": "HookPurple", "badge_style": "BadgePurple"},
    "warm_cta": {"sub_style": "SubWarm", "active_color": "&H0033B5FF&", "keyword_color": "&H0066FFCC&", "hook_style": "HookWarm", "badge_style": "BadgeWarm"},
}


def get_audio_duration(file_path: str) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", file_path],
        text=True,
    ).strip()
    return float(out)


def fmt_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h, m, s = int(seconds // 3600), int((seconds % 3600) // 60), int(seconds % 60)
    cs = min(99, int(round((seconds - int(seconds)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def escape_ass(text: str) -> str:
    return text.replace("{", "").replace("}", "").replace("\n", " ")


def estimate_word_timings(text: str, total_dur: float):
    words = text.split()
    if not words:
        return []
    weights = [max(len(re.sub(r"\W+", "", w)), 2) for w in words]
    total_w = sum(weights)
    timings, cur = [], 0.0
    for w, wt in zip(words, weights):
        wdur = total_dur * (wt / total_w)
        timings.append({"word": w, "start": cur, "end": cur + wdur})
        cur += wdur
    return timings


async def synth_edge_tts(text: str, voice: str, out_mp3: str):
    if not voice.startswith("vi-"):
        voice = "vi-VN-HoaiMyNeural"
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="+6%")
    word_timings = []
    with open(out_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 10_000_000.0
                d = chunk["duration"] / 10_000_000.0
                word_timings.append({"word": chunk["text"], "start": s, "end": s + max(d, 0.08)})
    dur = get_audio_duration(out_mp3)
    return dur, (word_timings or estimate_word_timings(text, dur))


def synth_gemini_tts(text: str, voice: str, out_mp3: str):
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    tts_model = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts").strip()
    voice_name = voice if voice in {"Aoede", "Kore", "Puck", "Charon", "Fenrir", "Zephyr"} else "Aoede"

    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=tts_model,
        contents=f"Đọc tự nhiên, truyền cảm, rõ chữ bằng tiếng Việt với nhịp độ video ngắn cuốn hút: {text}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name))
            ),
        ),
    )
    pcm_bytes = next((p.inline_data.data for p in resp.candidates[0].content.parts if getattr(p, "inline_data", None) and p.inline_data.data), None)
    if not pcm_bytes:
        raise RuntimeError("Gemini TTS không trả về dữ liệu âm thanh.")

    wav_tmp = out_mp3.replace(".mp3", ".wav")
    with wave.open(wav_tmp, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(pcm_bytes)

    subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-c:a", "libmp3lame", "-b:a", "192k", out_mp3], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(wav_tmp)
    dur = get_audio_duration(out_mp3)
    return dur, estimate_word_timings(text, dur)


def build_word_highlight_events(word_timings, base_time, theme_cfg, highlight_phrase):
    events = []
    hl_tokens = set(re.sub(r"[^\w\s]", "", highlight_phrase.lower()).split())
    sub_style, active_col, kw_col = theme_cfg["sub_style"], theme_cfg["active_color"], theme_cfg["keyword_color"]

    for i in range(0, len(word_timings), 4):
        group = word_timings[i:i + 4]
        for active_idx, item in enumerate(group):
            s_t = base_time + item["start"]
            e_t = base_time + (group[active_idx + 1]["start"] if active_idx + 1 < len(group) else item["end"])
            if e_t <= s_t + 0.03:
                e_t = s_t + 0.08

            rendered = []
            for j, wobj in enumerate(group):
                w_txt = escape_ass(wobj["word"])
                clean_w = re.sub(r"[^\w]", "", w_txt.lower())
                if j == active_idx:
                    rendered.append(f"{{\c{active_col}\fscx112\fscy112}}{w_txt}{{\r}}")
                elif clean_w and clean_w in hl_tokens:
                    rendered.append(f"{{\c{kw_col}}}{w_txt}{{\r}}")
                else:
                    rendered.append(w_txt)
            events.append(f"Dialogue: 2,{fmt_ass_time(s_t)},{fmt_ass_time(e_t)},{sub_style},,0,0,0,,{' '.join(rendered)}")
    return events


async def generate_all_voices():
    engine = os.environ.get("TTS_ENGINE", "edge-tts").strip().lower()
    voice = os.environ.get("TTS_VOICE", "vi-VN-HoaiMyNeural").strip()
    with open(SCRIPT_PATH, "r", encoding="utf-8") as f:
        script = json.load(f)

    timeline, ass_events, current_time = [], [], 0.0
    for scene in script["scenes"]:
        sid, text = scene["id"], scene["voice_text"].strip()
        audio_path = os.path.join(AUDIO_DIR, f"scene_{sid}.mp3")
        theme_key = scene.get("text_theme", "hook_gold")
        theme_cfg = THEME_CONFIG.get(theme_key, THEME_CONFIG["hook_gold"])

        print(f"[Step 3] Tạo giọng đọc cảnh {sid} ({engine})...")
        if engine == "gemini-tts":
            try:
                dur, word_timings = synth_gemini_tts(text, voice, audio_path)
            except Exception as e:
                print(f"[Step 3] Gemini TTS lỗi ({e}) -> chuyển dự phòng sang Edge-TTS.")
                dur, word_timings = await synth_edge_tts(text, "vi-VN-HoaiMyNeural", audio_path)
        else:
            dur, word_timings = await synth_edge_tts(text, voice, audio_path)

        start_t, end_t = current_time, current_time + dur
        timeline.append({
            "id": sid, "audio_path": audio_path, "duration": dur, "start": start_t, "end": end_t,
            "visual_keyword": scene.get("visual_keyword", "abstract"),
            "layout": scene.get("layout", "fullscreen_zoom"),
            "text_theme": theme_key, "sfx": scene.get("sfx", "whoosh"),
        })

        ass_events.extend(build_word_highlight_events(word_timings, start_t, theme_cfg, scene.get("highlight_word", "")))

        badge = escape_ass(scene.get("badge_text", "").strip())
        if badge:
            ass_events.append(f"Dialogue: 3,{fmt_ass_time(start_t)},{fmt_ass_time(end_t)},{theme_cfg['badge_style']},,0,0,0,,{{\fscx85\fscy85\t(0,160,\fscx100\fscy100)}}  {badge}  ")

        overlay = escape_ass(scene.get("overlay_text", "").strip())
        if overlay:
            ass_events.append(f"Dialogue: 4,{fmt_ass_time(start_t)},{fmt_ass_time(min(start_t + 2.6, end_t))},{theme_cfg['hook_style']},,0,0,0,,{{\fad(120,220)\fscx90\fscy90\t(0,180,\fscx103\fscy103)\t(180,320,\fscx100\fscy100)}}{overlay}")

        current_time = end_t

    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: SubGold,DejaVu Sans,64,&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,3,2,80,80,470,1
Style: SubCyan,Liberation Sans,62,&H00F8FAFC,&H00FFF000,&H0018181B,&HA0101827,-1,0,0,0,100,100,1,0,3,10,0,2,80,80,470,1
Style: SubCoral,DejaVu Sans,64,&H00FFFFFF,&H006B6BFF,&H00110022,&H85000000,-1,0,0,0,100,100,1,0,1,5,3,2,80,80,470,1
Style: SubMint,Noto Sans,62,&H00FFFFFF,&H0099FF66,&H000A2E1A,&HA00A2218,-1,0,0,0,100,100,1,0,3,10,0,2,80,80,470,1
Style: SubPurple,DejaVu Sans,62,&H00FAF5FF,&H00FF99CC,&H002E1065,&H80000000,-1,1,0,0,100,100,1,0,1,5,3,2,80,80,470,1
Style: SubWarm,Liberation Sans,64,&H00FFFFFF,&H0033B5FF,&H001C1917,&HA01C1917,-1,0,0,0,100,100,1,0,3,10,0,2,80,80,470,1
Style: HookGold,DejaVu Sans,74,&H0000D7FF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,4,8,70,70,290,1
Style: HookCyan,Liberation Sans,70,&H00FFF000,&H00FFFFFF,&H000F172A,&HB00F172A,-1,0,0,0,100,100,2,0,3,12,0,8,70,70,290,1
Style: HookCoral,DejaVu Sans,72,&H00FFFFFF,&H00FFFFFF,&H002222DC,&HC02222DC,-1,0,0,0,100,100,2,0,3,14,0,8,70,70,290,1
Style: HookMint,Noto Sans,70,&H0099FF66,&H00FFFFFF,&H00062818,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,8,70,70,290,1
Style: HookPurple,DejaVu Sans,70,&H00FF99CC,&H00FFFFFF,&H002E1065,&HA01E1B4B,-1,1,0,0,100,100,2,0,3,12,0,8,70,70,290,1
Style: HookWarm,Liberation Sans,72,&H0033B5FF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,4,8,70,70,290,1
Style: BadgeGold,DejaVu Sans,36,&H00000000,&H00000000,&H0000D7FF,&HE000D7FF,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1
Style: BadgeCyan,Liberation Sans,36,&H000F172A,&H000F172A,&H00FFF000,&HE0FFF000,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1
Style: BadgeCoral,DejaVu Sans,36,&H00FFFFFF,&H00FFFFFF,&H003B3BFF,&HE03B3BFF,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1
Style: BadgeMint,Noto Sans,36,&H00052E16,&H00052E16,&H0099FF66,&HE099FF66,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1
Style: BadgePurple,DejaVu Sans,36,&H00FFFFFF,&H00FFFFFF,&H00B55CE6,&HE0B55CE6,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1
Style: BadgeWarm,DejaVu Sans,36,&H00000000,&H00000000,&H0033B5FF,&HE033B5FF,-1,0,0,0,100,100,2,0,3,10,0,8,80,80,195,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(SUB_PATH, "w", encoding="utf-8") as f:
        f.write(ass_header + "\n".join(ass_events) + "\n")
    with open(TIMELINE_PATH, "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"[Step 3] Hoàn tất! Tổng thời lượng: {current_time:.2f}s")


if __name__ == "__main__":
    asyncio.run(generate_all_voices())

import os
import json
import subprocess

WORK_DIR = "work"
NORM_DIR = os.path.join(WORK_DIR, "norm")
SFX_DIR = os.path.join(WORK_DIR, "sfx")
OUT_DIR = "output"
TIMELINE_PATH = os.path.join(WORK_DIR, "timeline.json")
SUB_PATH = os.path.join(WORK_DIR, "subtitles.ass")
BGM_PATH = "bgm.mp3"
FINAL_VIDEO = os.path.join(OUT_DIR, "final_9x16.mp4")

os.makedirs(NORM_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

THEME_ACCENT_HEX = {
    "hook_gold": "0xFFD700", "cyan_tech": "0x00F0FF", "coral_alert": "0xFF5555",
    "mint_tip": "0x66FF99", "purple_story": "0xC084FC", "warm_cta": "0xFFA733",
}


def run(cmd):
    subprocess.run(cmd, check=True)


def render_scene_layout(broll: str, out_clip: str, duration: float, layout: str, theme: str):
    accent = THEME_ACCENT_HEX.get(theme, "0xFFD700")
    frames = max(int(duration * 30), 30)

    if layout == "framed_card":
        fc = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.22:saturation=0.85,fps=30[bg];"
            f"[0:v]scale=900:1000:force_original_aspect_ratio=increase,crop=900:1000,pad=916:1016:8:8:color={accent},fps=30[fg];"
            "[bg][fg]overlay=(W-w)/2:430[v]"
        )
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", broll, "-t", f"{duration:.3f}", "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_clip]
    elif layout == "cinematic_bars":
        fc = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.06:contrast=1.12:saturation=1.12,fps=30,"
            "drawbox=x=0:y=0:w=1080:h=160:color=black@0.85:t=fill,drawbox=x=0:y=1760:w=1080:h=160:color=black@0.85:t=fill,"
            f"drawbox=x=140:y=160:w=800:h=6:color={accent}@0.95:t=fill,drawbox=x=140:y=1754:w=800:h=6:color={accent}@0.95:t=fill[v]"
        )
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", broll, "-t", f"{duration:.3f}", "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_clip]
    elif layout == "quote_spotlight":
        fc = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=18:3,eq=brightness=-0.16:contrast=1.08,fps=30,"
            f"drawbox=x=70:y=1180:w=940:h=340:color=black@0.58:t=fill,drawbox=x=70:y=1180:w=12:h=340:color={accent}@0.95:t=fill,"
            "drawbox=x=70:y=260:w=940:h=170:color=black@0.42:t=fill[v]"
        )
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", broll, "-t", f"{duration:.3f}", "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_clip]
    elif layout == "split_accent":
        fc = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.05:contrast=1.08:saturation=1.15,fps=30,"
            f"drawbox=x=0:y=1240:w=1080:h=680:color=black@0.45:t=fill,drawbox=x=0:y=0:w=1080:h=14:color={accent}@0.95:t=fill[v]"
        )
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", broll, "-t", f"{duration:.3f}", "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_clip]
    else:
        vf = (
            f"scale=1160:2060:force_original_aspect_ratio=increase,crop=1160:2060,"
            f"scale=w='1080+80*(n/{frames})':h='1920+140*(n/{frames})':eval=frame,"
            "crop=1080:1920,eq=brightness=-0.06:contrast=1.06:saturation=1.08,vignette=PI/5,fps=30"
        )
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", broll, "-t", f"{duration:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_clip]
    run(cmd)


def mix_audio_with_sfx_and_bgm(concat_audio: str, timeline: list, out_audio: str):
    inputs = ["-i", concat_audio]
    filter_parts = ["[0:a]aresample=44100,volume=1.0[voice]"]
    mix_labels = ["[voice]"]
    input_idx = 1

    for item in timeline:
        sfx_name = item.get("sfx", "whoosh")
        sfx_file = os.path.join(SFX_DIR, f"{sfx_name}.wav")
        if not os.path.exists(sfx_file):
            continue
        delay_ms = max(0, int(item["start"] * 1000))
        inputs.extend(["-i", sfx_file])
        lbl = f"sfx{input_idx}"
        vol = "-12dB" if sfx_name in ("boom", "ding", "chime") else "-14dB"
        filter_parts.append(f"[{input_idx}:a]aresample=44100,volume={vol},adelay={delay_ms}|{delay_ms}[{lbl}]")
        mix_labels.append(f"[{lbl}]")
        input_idx += 1

    if os.path.exists(BGM_PATH):
        inputs.extend(["-stream_loop", "-1", "-i", BGM_PATH])
        filter_parts.append(f"[{input_idx}:a]aresample=44100,volume=-22dB[bgm]")
        mix_labels.append("[bgm]")

    filter_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[aout]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts), "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", out_audio])


def main():
    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline = json.load(f)

    video_entries, audio_entries = [], []
    for item in timeline:
        sid, dur = item["id"], item["duration"]
        norm_clip = os.path.join(NORM_DIR, f"scene_{sid}.mp4")
        print(f"[Step 5] Render cảnh {sid} ({dur:.2f}s) | {item.get('layout')} | {item.get('text_theme')}...")
        render_scene_layout(item["broll_path"], norm_clip, dur, item.get("layout", "fullscreen_zoom"), item.get("text_theme", "hook_gold"))
        video_entries.append(f"file '{os.path.abspath(norm_clip)}'")
        audio_entries.append(f"file '{os.path.abspath(item['audio_path'])}'")

    video_list_path, audio_list_path = os.path.join(WORK_DIR, "video_list.txt"), os.path.join(WORK_DIR, "audio_list.txt")
    with open(video_list_path, "w", encoding="utf-8") as f:
        f.write("\n".join(video_entries) + "\n")
    with open(audio_list_path, "w", encoding="utf-8") as f:
        f.write("\n".join(audio_entries) + "\n")

    concat_video, concat_audio, mixed_audio = os.path.join(WORK_DIR, "concat_video.mp4"), os.path.join(WORK_DIR, "concat_audio.mp3"), os.path.join(WORK_DIR, "mixed_audio.m4a")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", video_list_path, "-c", "copy", concat_video])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", audio_list_path, "-c:a", "libmp3lame", "-b:a", "192k", concat_audio])
    mix_audio_with_sfx_and_bgm(concat_audio, timeline, mixed_audio)

    ass_escaped = SUB_PATH.replace("\\", "/").replace(":", "\\:")
    run([
        "ffmpeg", "-y", "-i", concat_video, "-i", mixed_audio,
        "-vf", f"ass={ass_escaped}", "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", FINAL_VIDEO,
    ])
    print(f"[Step 5] THÀNH CÔNG! File: {FINAL_VIDEO} ({os.path.getsize(FINAL_VIDEO) / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()

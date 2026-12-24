"""Build a short (~75-85s), punchy 1920x1080 HD walkthrough MP4 with natural Tamil voiceover.

Voice: ta-IN-PallaviNeural (edge-tts) — clear, natural Indian Tamil narration.
Captions: Crisp English UI labels matching the portal (avoids broken shaping without libraqm).
"""

from __future__ import annotations

import asyncio
import math
import subprocess
import tempfile
import textwrap
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FPS = 24
VOICE = "ta-IN-PallaviNeural"
RATE = "+6%"

ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = Path(__file__).resolve().parent
SHOTS = BUILD_DIR / "shots"
AUDIO_DIR = BUILD_DIR / "audio_ta"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
LOGO_PATH = ROOT / "frontend" / "public" / "malar-logo-hd.png"
OUT_MP4 = ROOT / "docs" / "Malar_Silks_Tamil_Quick_Guide.mp4"

MAROON = (122, 19, 22)
MARIGOLD = (226, 143, 53)
MARIGOLD_LIGHT = (245, 201, 130)
WHITE = (255, 255, 255)

# Tight 6-scene Tamil marketing & analytics quick guide (~75-85s total)
SCENES = [
    {
        "id": "00_intro",
        "type": "title",
        "chapter": "MALAR SILKS PORTAL",
        "title": "Retail Intelligence &\nMarketing Guide",
        "subtitle": "Fast analytics, sales exports & customer campaigns from live GoFrugal data.",
        "narration": (
            "மலர் சில்க்ஸ் ரீடெயில் இன்டெலிஜென்ஸ் தளத்திற்கு வரவேற்கிறோம். "
            "உங்கள் விற்பனை தகவல்களை பகுப்பாய்வு செய்வதும், மார்க்கெட்டிங் ரிப்போர்ட்டுகளை எடுப்பதும் "
            "இப்போது மிகவும் எளிது."
        ),
        "caption": "Analyze showroom performance & build marketing reports in minutes.",
    },
    {
        "id": "01_dashboard",
        "type": "shot",
        "file": "02_dashboard.png",
        "chapter": "01 · EXECUTIVE DASHBOARD",
        "zoom": (1.00, 1.04),
        "narration": (
            "டேஷ்போர்டில் தினசரி, மாதாந்திர மற்றும் நிதியாண்டு விற்பனை, சராசரி பில் மதிப்பு, "
            "மற்றும் ரிட்டர்ன்ஸ் அனைத்தையும் உடனே பார்க்கலாம். எந்த ஷோரூம் மற்றும் பிரிவு "
            "அதிகம் விற்பனையாகிறது என்பதை உடனடியாக அறிந்து கொள்ளலாம்."
        ),
        "caption": "Daily, Monthly & Indian FY sales, avg bill value, returns & category mix.",
    },
    {
        "id": "02_sales",
        "type": "shot",
        "file": "05_sales.png",
        "chapter": "02 · SALES REPORTS & EXPORTS",
        "zoom": (1.00, 1.035),
        "narration": (
            "சேல்ஸ் பகுதியில் தினசரி, வாராந்திர, மாதாந்திர அல்லது நிதியாண்டு ரிப்போர்ட்டுகளை "
            "ஷோரூம் வாரியாக வடிகட்டி, ஒரே கிளிக்கில் சி.எஸ்.வி அல்லது எக்செல் கோப்பாக டவுன்லோடு "
            "செய்து நிர்வாகம் மற்றும் மார்க்கெட்டிங் குழுவுடன் பகிரலாம்."
        ),
        "caption": "Filter by showroom or period & export CSV / Excel reports in one click.",
    },
    {
        "id": "03_comparisons",
        "type": "shot",
        "file": "06_comparisons.png",
        "chapter": "03 · CAMPAIGN & FY COMPARISONS",
        "zoom": (1.00, 1.035),
        "narration": (
            "கம்பேரிசன்ஸ் பகுதியில் கடந்த ஆண்டு, கடந்த மாதம், அல்லது சில்க்ஸ் மற்றும் "
            "மேட்சிங் சென்டர் இடையிலான வளர்ச்சியை ஒப்பிட்டு, பண்டிகை ஆஃபர்கள் மற்றும் "
            "விளம்பரங்களின் உண்மையான பலனை துல்லியமாக அளவிடலாம்."
        ),
        "caption": "Compare FY, YoY, MoM, or Silks vs Matching to measure campaign growth.",
    },
    {
        "id": "04_customers",
        "type": "shot",
        "file": "08_customers.png",
        "chapter": "04 · MARKETING & REPEAT BUYERS",
        "zoom": (1.00, 1.04),
        "narration": (
            "மார்க்கெட்டிங்கிற்கு இது மிகச் சிறந்த கருவி. இரண்டு லட்சத்து அறுபதாயிரத்திற்கும் "
            "மேற்பட்ட வாடிக்கையாளர்களில் மீண்டும் வாங்கும் வாடிக்கையாளர்களை தனியாகப் பிரித்து, "
            "அவர்களின் போன் நம்பர் பட்டியலை சி.எஸ்.வி ஆக எடுத்து வாட்ஸ்அப் மற்றும் "
            "எஸ்.எம்.எஸ் பிரச்சாரங்களுக்கு பயன்படுத்தலாம்."
        ),
        "caption": "Filter 1.29L+ Repeat Buyers & export CSV lists for WhatsApp & SMS campaigns.",
    },
    {
        "id": "05_bills_outro",
        "type": "shot",
        "file": "09_bills_pdf.png",
        "chapter": "05 · DUPLICATE BILL PDF",
        "zoom": (1.00, 1.03),
        "narration": (
            "வாடிக்கையாளர் சேவைக்கு எந்த பில்லையும் உடனே தேடி, மலர் சில்க்ஸ் லோகோவுடன் கூடிய "
            "டூப்ளிகேட் பி.டி.எப் பிரிண்ட் எடுக்கலாம். அனைத்தும் பாதுகாப்பாக ஆடிட் லாக்கில் "
            "பதிவாகும். துல்லியமான தகவல்களுடன் மலர் சில்க்ஸ் வளர்ச்சியை அடுத்த கட்டத்திற்கு "
            "கொண்டு செல்லுங்கள்!"
        ),
        "caption": "Retrieve any invoice & download a branded Malar Silks A4 Duplicate PDF.",
    },
]


def load_font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf"]
        if serif
        else [r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_silk_bg() -> Image.Image:
    img = Image.new("RGB", (W, H), MAROON)
    draw = ImageDraw.Draw(img, "RGBA")
    for y in range(H):
        t = y / H
        draw.line(
            [(0, y), (W, y)],
            fill=(int(MAROON[0] * (1 - 0.42 * t)), int(MAROON[1] * (1 - 0.45 * t)), int(MAROON[2] * (1 - 0.40 * t)), 255),
        )
    for x in range(-H, W + H, 26):
        draw.line([(x, 0), (x - H, H)], fill=(255, 255, 255, 7), width=1)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for rad in range(500, 40, -35):
        alpha = int(26 * (1 - rad / 500) ** 2)
        gd.ellipse([260 - rad, 220 - rad, 260 + rad, 220 + rad], fill=(226, 143, 53, alpha))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    ImageDraw.Draw(img, "RGBA").rounded_rectangle([54, 54, W - 54, H - 54], radius=24, outline=(226, 143, 53, 90), width=2)
    return img


def render_title_card(sc: dict) -> Image.Image:
    img = make_silk_bg()
    d = ImageDraw.Draw(img, "RGBA")
    if LOGO_PATH.exists():
        logo = Image.open(LOGO_PATH).convert("RGBA")
        lw = 320
        lh = int(logo.height * (lw / logo.width))
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        img.paste(logo, ((W - lw) // 2, 175), logo)

    f_eb = load_font(22, bold=True)
    eb = "TAMIL QUICK GUIDE  ·  MALAR SILKS"
    ew = d.textbbox((0, 0), eb, font=f_eb)[2]
    px = (W - ew) // 2
    d.rounded_rectangle([px - 28, 415, px + ew + 28, 462], radius=24, fill=(77, 9, 11, 175), outline=(226, 143, 53, 185), width=2)
    d.text((px, 424), eb, font=f_eb, fill=MARIGOLD_LIGHT)

    d.multiline_text((W // 2, 610), sc["title"], font=load_font(86, bold=True, serif=True), fill=WHITE, anchor="mm", align="center", spacing=14)
    d.rounded_rectangle([W // 2 - 90, 738, W // 2 + 90, 744], radius=3, fill=MARIGOLD)
    d.text((W // 2, 800), sc["subtitle"], font=load_font(30), fill=(242, 224, 217), anchor="mm")
    return img


def get_audio_duration(ffmpeg_exe: str, mp3_path: Path) -> float:
    res = subprocess.run([ffmpeg_exe, "-i", str(mp3_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 6.0


async def synthesize_all_audio(ffmpeg_exe: str) -> list[tuple[dict, Path, float]]:
    results = []
    for sc in SCENES:
        mp3 = AUDIO_DIR / f"{sc['id']}.mp3"
        print(f"Tamil TTS: {sc['id']}...")
        await edge_tts.Communicate(sc["narration"], VOICE, rate=RATE).save(str(mp3))
        dur = get_audio_duration(ffmpeg_exe, mp3)
        print(f"  -> {dur:.2f}s")
        results.append((sc, mp3, dur))
    return results


def draw_overlays(base: Image.Image, chapter: str, caption: str, progress: float, is_title: bool) -> Image.Image:
    out = base.convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    if not is_title:
        f_ch = load_font(21, bold=True)
        cw = d.textbbox((0, 0), chapter, font=f_ch)[2]
        d.rounded_rectangle([32, 24, 32 + cw + 46, 68], radius=22, fill=(89, 12, 15, 232), outline=(226, 143, 53, 210), width=2)
        d.ellipse([48, 39, 60, 51], fill=MARIGOLD)
        d.text((70, 34), chapter, font=f_ch, fill=MARIGOLD_LIGHT)

        f_cap = load_font(26)
        wrapped = textwrap.wrap(caption, width=80)[:2]
        line_h = 34
        box_h = 28 + len(wrapped) * line_h
        by = H - box_h - 32
        bx1, bx2 = 130, W - 130
        d.rounded_rectangle([bx1, by, bx2, by + box_h], radius=14, fill=(48, 7, 9, 230), outline=(226, 143, 53, 125), width=1)
        d.rounded_rectangle([bx1, by + 10, bx1 + 7, by + box_h - 10], radius=3, fill=MARIGOLD)
        ty = by + 14
        for ln in wrapped:
            d.text((W // 2, ty + line_h // 2), ln, font=f_cap, fill=WHITE, anchor="mm")
            ty += line_h
    d.rectangle([0, H - 7, W, H], fill=(0, 0, 0, 90))
    pw = int(W * max(0.0, min(1.0, progress)))
    if pw > 0:
        d.rectangle([0, H - 7, pw, H], fill=(226, 143, 53, 255))
    return Image.alpha_composite(out, overlay).convert("RGB")


def ken_burns_frame(src: Image.Image, zoom: float) -> Image.Image:
    sw, sh = src.size
    scale = max(W / sw, H / sh) * zoom
    nw, nh = int(sw * scale), int(sh * scale)
    resized = src.resize((nw, nh), Image.Resampling.BILINEAR)
    left, top = (nw - W) // 2, (nh - H) // 2
    return resized.crop((left, top, left + W, top + H))


def concat_audio(ffmpeg_exe: str, items: list[tuple[dict, Path, float]], out_wav: Path) -> list[float]:
    seg_files, durs = [], []
    with tempfile.TemporaryDirectory() as td:
        for idx, (_, mp3, dur) in enumerate(items):
            total_dur = max(4.0, dur + 0.85)
            durs.append(total_dur)
            seg = Path(td) / f"seg_{idx:02d}.wav"
            subprocess.run(
                [ffmpeg_exe, "-y", "-i", str(mp3), "-af", f"adelay=300|300,apad=whole_dur={total_dur:.3f},aresample=44100", "-ac", "2", "-ar", "44100", str(seg)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )
            seg_files.append(seg)
        lst = Path(td) / "concat.txt"
        lst.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
        subprocess.run([ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_wav)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return durs


def main() -> None:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    items = asyncio.run(synthesize_all_audio(ff))
    master_wav = AUDIO_DIR / "master_ta.wav"
    scene_durs = concat_audio(ff, items, master_wav)
    total_dur = sum(scene_durs)
    total_frames = int(round(total_dur * FPS))
    print(f"Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS} fps)")

    imgs = [render_title_card(sc) if sc["type"] == "title" else Image.open(SHOTS / sc["file"]).convert("RGB") for sc, _, _ in items]

    proc = subprocess.Popen(
        [
            ff, "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(master_wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    fade_frames = int(FPS * 0.35)
    prev_last = None
    written = 0
    for idx, (sc, _, _) in enumerate(items):
        n_frames = max(1, int(round(scene_durs[idx] * FPS)))
        src = imgs[idx]
        is_title = sc["type"] == "title"
        z0, z1 = sc.get("zoom", (1.0, 1.0))
        for f in range(n_frames):
            ease = 0.5 - 0.5 * math.cos(math.pi * (f / max(1, n_frames - 1)))
            frame = src if is_title else ken_burns_frame(src, z0 + (z1 - z0) * ease)
            frame = draw_overlays(frame, sc["chapter"], sc["caption"], (written + 1) / max(1, total_frames), is_title)
            if prev_last is not None and f < fade_frames:
                frame = Image.blend(prev_last, frame, (f + 1) / fade_frames)
            proc.stdin.write(frame.tobytes())
            written += 1
        prev_last = frame
        print(f"  Rendered {idx+1}/{len(items)}: {sc['id']} ({scene_durs[idx]:.1f}s)")

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed: {err[-600:]}")

    print(f"\nDONE: {OUT_MP4} | {OUT_MP4.stat().st_size / (1024*1024):.2f} MB | {total_dur:.1f}s")
    cur = 0.0
    for sc, dur in zip(SCENES, scene_durs):
        mm, ss = divmod(int(cur), 60)
        print(f"  {mm:02d}:{ss:02d}  {sc['chapter']}")
        cur += dur


if __name__ == "__main__":
    main()

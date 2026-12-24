"""Build a polished 1920x1080 HD narrated marketing & analytics walkthrough MP4 for Malar Silks.

Pipeline:
1. Synthesizes natural Indian-English voiceover narration via edge-tts (en-IN-NeerjaNeural).
2. Builds branded royal-maroon & marigold Intro/Outro cards and overlays chapter pills,
   subtle Ken Burns zoom, spotlight highlights, readable subtitle bar, and progress bar.
3. Streams RGB24 frames directly into bundled ffmpeg (H.264 yuv420p + AAC 192kbps + faststart).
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
VOICE = "en-IN-NeerjaNeural"
RATE = "+2%"

ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = Path(__file__).resolve().parent
SHOTS = BUILD_DIR / "shots"
AUDIO_DIR = BUILD_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
LOGO_PATH = ROOT / "frontend" / "public" / "malar-logo-hd.png"
OUT_MP4 = ROOT / "docs" / "Malar_Silks_Analytics_Marketing_Walkthrough.mp4"

# Brand colors
MAROON = (122, 19, 22)
MAROON_DARK = (66, 8, 10)
MARIGOLD = (226, 143, 53)
MARIGOLD_LIGHT = (245, 201, 130)
IVORY = (251, 248, 243)
WHITE = (255, 255, 255)

# Storyboard scenes focused on analysis & creating marketing/management reports
SCENES = [
    {
        "id": "00_intro",
        "type": "title",
        "chapter": "MALAR SILKS PORTAL",
        "title": "Retail Intelligence &\nMarketing Report Guide",
        "subtitle": "Turn live GoFrugal RPOS7 data into daily insights, customer campaigns, and executive reports.",
        "narration": (
            "Welcome to the Malar Silks Internal Retail Management and Intelligence System. "
            "In this quick walkthrough, you will learn how to analyze showroom performance, "
            "spot fast-moving collections, target repeat customers for marketing campaigns, "
            "and export presentation-ready reports in minutes."
        ),
        "caption": "Turn live GoFrugal RPOS7 data into daily insights, marketing campaigns & executive reports.",
    },
    {
        "id": "01_login",
        "type": "shot",
        "file": "01_login.png",
        "chapter": "01 · SECURE ACCESS",
        "zoom": (1.00, 1.03),
        "narration": (
            "Everything begins with authorized sign-in. Each team member logs in with their own "
            "role-based account — whether Super Admin, Management, Branch Manager, or Staff. "
            "All business data is read strictly in read-only mode, so your live GoFrugal billing stays completely safe."
        ),
        "caption": "Role-based sign-in protects customer & revenue data while keeping GoFrugal billing strictly read-only.",
    },
    {
        "id": "02_dashboard",
        "type": "shot",
        "file": "02_dashboard.png",
        "chapter": "02 · EXECUTIVE DASHBOARD",
        "zoom": (1.00, 1.04),
        "narration": (
            "The Executive Dashboard gives you an instant health check across Silks, Matching Centre Palace, "
            "and Thulasi Malar. Track latest-day sales, monthly revenue, Indian Financial Year performance, "
            "average bill value, returns, discounts, and cancelled bills — all powered by real transaction records."
        ),
        "caption": "Monitor daily, monthly & Indian FY sales, average bill value, returns, and daily trends at a glance.",
    },
    {
        "id": "03_dashboard_lower",
        "type": "shot",
        "file": "03_dashboard_lower.png",
        "chapter": "03 · SHOWROOM & TOP PRODUCTS",
        "zoom": (1.00, 1.035),
        "narration": (
            "Scroll down to compare showroom divisions side by side, discover your top-selling product lines, "
            "and inspect the latest bills. Marketing teams can quickly see which categories drive the highest revenue "
            "before planning festive promotions, social media ads, or window displays."
        ),
        "caption": "Identify winning divisions and top-selling categories to guide festive promotions and campaigns.",
    },
    {
        "id": "04_sidebar_hover",
        "type": "shot",
        "file": "04_sidebar_hover.png",
        "chapter": "04 · SMART NAVIGATION",
        "zoom": (1.00, 1.025),
        "narration": (
            "To give your charts maximum breathing room, the royal maroon navigation rail stays tucked away cleanly. "
            "Simply hover over the left edge to glide it open, jump between Overview, Retail Analytics, and Administration, "
            "or click the pin icon whenever you prefer to keep it locked open."
        ),
        "caption": "Hover over the left rail to glide open navigation — or pin it open for uninterrupted report building.",
    },
    {
        "id": "05_sales",
        "type": "shot",
        "file": "05_sales.png",
        "chapter": "05 · SALES REPORTS & EXPORTS",
        "zoom": (1.00, 1.035),
        "narration": (
            "Need a weekly campaign recap or monthly marketing deck? Open Sales Intelligence, switch between Daily, "
            "Weekly, Monthly, Quarterly, Calendar Year, or Indian Financial Year views, and filter by showroom or date range. "
            "With one click, download clean CSV or formatted Excel reports ready to share with leadership."
        ),
        "caption": "Filter by showroom, period, or Indian FY — then export ready-to-share CSV or Excel reports in one click.",
    },
    {
        "id": "06_comparisons",
        "type": "shot",
        "file": "06_comparisons.png",
        "chapter": "06 · CAMPAIGN & FY COMPARISONS",
        "zoom": (1.00, 1.035),
        "narration": (
            "Use Business Comparisons to measure real growth. Compare Financial Year against Financial Year, "
            "Month-over-Month, Year-over-Year, or Silks versus Matching Centre. "
            "This makes it effortless to verify whether a festival sale or marketing push truly lifted revenue and basket size."
        ),
        "caption": "Compare FY, YoY, MoM, or Silks vs Matching to measure exact campaign and festival growth.",
    },
    {
        "id": "07_inventory",
        "type": "shot",
        "file": "07_inventory.png",
        "chapter": "07 · FAST & SLOW MOVERS",
        "zoom": (1.00, 1.035),
        "narration": (
            "Inventory and Stock Flow automatically classifies products into Fast, Medium, Slow, and Dormant movers "
            "based on transaction velocity. Marketing teams can promote slow-moving stock with targeted offers, "
            "while merchandising focuses restocking on high-demand bestsellers — and export the list straight to Excel."
        ),
        "caption": "Spot Fast vs Slow & Dormant movers to plan clearance offers and stock bestsellers ahead of peak seasons.",
    },
    {
        "id": "08_customers",
        "type": "shot",
        "file": "08_customers.png",
        "chapter": "08 · CUSTOMER MARKETING LISTS",
        "zoom": (1.00, 1.04),
        "narration": (
            "This is a powerhouse for marketing. Customer Intelligence segments over two hundred and sixty thousand buyers "
            "into Repeat Buyers, Single-Visit shoppers, and Walk-ins. Filter Repeat Buyers by showroom, view their lifetime spend "
            "and phone numbers, and export clean CSV lists for WhatsApp, SMS, or loyalty outreach campaigns."
        ),
        "caption": "Segment 260K+ shoppers into Repeat or Single-Visit buyers and export CSV lists for WhatsApp & SMS campaigns.",
    },
    {
        "id": "09_bills_pdf",
        "type": "shot",
        "file": "09_bills_pdf.png",
        "chapter": "09 · BILL LOOKUP & DUPLICATE PDF",
        "zoom": (1.00, 1.03),
        "narration": (
            "For customer support and post-sale service, retrieve any original invoice in seconds by bill number, "
            "customer name, mobile number, or date. Preview the branded Malar Silks duplicate copy, print cleanly to A4, "
            "or download a professional PDF — every view and print is logged automatically."
        ),
        "caption": "Retrieve any invoice in seconds and print or download a branded A4 Malar Silks Duplicate Copy PDF.",
    },
    {
        "id": "10_audit_logs",
        "type": "shot",
        "file": "10_audit_logs.png",
        "chapter": "10 · SECURITY & AUDIT TRAIL",
        "zoom": (1.00, 1.03),
        "narration": (
            "Finally, every sign-in, report export, bill retrieval, and user change is captured in a tamper-evident, "
            "hash-chained Audit Log. That keeps your marketing exports and customer information accountable and secure."
        ),
        "caption": "Every login, export, bill print, and admin action is recorded in a tamper-evident audit trail.",
    },
    {
        "id": "11_outro",
        "type": "outro",
        "chapter": "READY TO GET STARTED",
        "title": "From Raw Data to\nSmarter Retail Growth",
        "subtitle": "Dashboard Insights  ·  Sales & FY Exports  ·  Repeat-Buyer Campaigns  ·  Branded Duplicate PDFs",
        "narration": (
            "You are now ready to turn everyday retail data into smarter decisions and stronger marketing campaigns "
            "for Malar Silks. Sign in anytime at your internal portal, explore your showroom insights, "
            "and build your next winning report."
        ),
        "caption": "Malar Silks Internal Retail Intelligence — smarter decisions, stronger campaigns, real data.",
    },
]


def load_font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if serif:
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\palab.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_silk_bg() -> Image.Image:
    """Create a rich royal-maroon silk-weave gradient background."""
    img = Image.new("RGB", (W, H), MAROON)
    draw = ImageDraw.Draw(img, "RGBA")
    # Soft vertical darkening
    for y in range(H):
        t = y / H
        r = int(MAROON[0] * (1 - 0.42 * t))
        g = int(MAROON[1] * (1 - 0.45 * t))
        b = int(MAROON[2] * (1 - 0.40 * t))
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))
    # Subtle diagonal woven sheen
    for x in range(-H, W + H, 26):
        draw.line([(x, 0), (x - H, H)], fill=(255, 255, 255, 7), width=1)
    # Marigold radial ambient glow (top-left)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for rad in range(520, 40, -30):
        alpha = int(28 * (1 - rad / 520) ** 2)
        gd.ellipse([260 - rad, 220 - rad, 260 + rad, 220 + rad], fill=(226, 143, 53, alpha))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    # Elegant double border frame
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([54, 54, W - 54, H - 54], radius=24, outline=(226, 143, 53, 85), width=2)
    return img


def render_title_card(scene: dict) -> Image.Image:
    img = make_silk_bg()
    d = ImageDraw.Draw(img, "RGBA")

    # Logo centered top
    if LOGO_PATH.exists():
        logo = Image.open(LOGO_PATH).convert("RGBA")
        lw = 320
        lh = int(logo.height * (lw / logo.width))
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        # Subtle glow pill matching exact maroon
        lx, ly = (W - lw) // 2, 165
        img.paste(logo, (lx, ly), logo)

    # Eyebrow pill
    f_eyebrow = load_font(22, bold=True)
    eb = scene["chapter"]
    eb_box = d.textbbox((0, 0), eb, font=f_eyebrow)
    ew = eb_box[2] - eb_box[0]
    px = (W - ew) // 2
    d.rounded_rectangle([px - 28, 405, px + ew + 28, 452], radius=24, fill=(77, 9, 11, 170), outline=(226, 143, 53, 180), width=2)
    d.text((px, 414), eb, font=f_eyebrow, fill=MARIGOLD_LIGHT)

    # Main Title
    f_title = load_font(86, bold=True, serif=True)
    d.multiline_text((W // 2, 595), scene["title"], font=f_title, fill=WHITE, anchor="mm", align="center", spacing=14)

    # Marigold divider
    d.rounded_rectangle([W // 2 - 90, 725, W // 2 + 90, 731], radius=3, fill=MARIGOLD)

    # Subtitle
    f_sub = load_font(30, bold=False)
    d.text((W // 2, 790), scene["subtitle"], font=f_sub, fill=(242, 224, 217), anchor="mm")

    if scene["type"] == "outro":
        # 4 clean highlight chips
        chips = ["Executive KPIs", "CSV & Excel Exports", "260K+ Customer Segments", "A4 Duplicate PDFs"]
        f_chip = load_font(22, bold=True)
        total_w = sum(d.textbbox((0, 0), c, font=f_chip)[2] + 54 for c in chips) + 18 * (len(chips) - 1)
        cx = (W - total_w) // 2
        for c in chips:
            cw = d.textbbox((0, 0), c, font=f_chip)[2] + 54
            d.rounded_rectangle([cx, 855, cx + cw, 906], radius=25, fill=(226, 143, 53, 45), outline=(226, 143, 53, 175), width=2)
            d.text((cx + cw // 2, 880), c, font=f_chip, fill=MARIGOLD_LIGHT, anchor="mm")
            cx += cw + 18

    return img


def get_audio_duration(ffmpeg_exe: str, mp3_path: Path) -> float:
    res = subprocess.run(
        [ffmpeg_exe, "-i", str(mp3_path)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
    )
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 6.0


async def synthesize_all_audio(ffmpeg_exe: str) -> list[tuple[dict, Path, float]]:
    results = []
    for sc in SCENES:
        mp3 = AUDIO_DIR / f"{sc['id']}.mp3"
        print(f"TTS generating: {sc['id']}...")
        comm = edge_tts.Communicate(sc["narration"], VOICE, rate=RATE)
        await comm.save(str(mp3))
        dur = get_audio_duration(ffmpeg_exe, mp3)
        print(f"  -> {dur:.2f}s ({mp3.stat().st_size:,} bytes)")
        results.append((sc, mp3, dur))
    return results


def draw_overlays(base: Image.Image, chapter: str, caption: str, progress: float, is_title: bool) -> Image.Image:
    """Draw chapter pill, readable bottom caption bar, and marigold progress bar."""
    out = base.convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    if not is_title:
        # Subtle top-left chapter badge
        f_ch = load_font(21, bold=True)
        cb = d.textbbox((0, 0), chapter, font=f_ch)
        cw = cb[2] - cb[0]
        d.rounded_rectangle([32, 24, 32 + cw + 46, 68], radius=22, fill=(89, 12, 15, 232), outline=(226, 143, 53, 210), width=2)
        d.ellipse([48, 39, 60, 51], fill=MARIGOLD)
        d.text((70, 34), chapter, font=f_ch, fill=MARIGOLD_LIGHT)

        # Clean lower-third caption bar
        f_cap = load_font(26, bold=False)
        wrapped = textwrap.wrap(caption, width=82)[:2]
        line_h = 34
        box_h = 30 + len(wrapped) * line_h
        by = H - box_h - 32
        bx1, bx2 = 110, W - 110
        d.rounded_rectangle([bx1, by, bx2, by + box_h], radius=14, fill=(48, 7, 9, 230), outline=(226, 143, 53, 120), width=1)
        # Left marigold accent strip
        d.rounded_rectangle([bx1, by + 10, bx1 + 7, by + box_h - 10], radius=3, fill=MARIGOLD)
        ty = by + 16
        for ln in wrapped:
            d.text((W // 2, ty + line_h // 2), ln, font=f_cap, fill=WHITE, anchor="mm")
            ty += line_h

    # Subtle bottom progress bar
    d.rectangle([0, H - 7, W, H], fill=(0, 0, 0, 90))
    pw = int(W * max(0.0, min(1.0, progress)))
    if pw > 0:
        d.rectangle([0, H - 7, pw, H], fill=(226, 143, 53, 255))

    return Image.alpha_composite(out, overlay).convert("RGB")


def ken_burns_frame(src: Image.Image, zoom: float) -> Image.Image:
    """Smooth centered resize/crop to exact 1920x1080."""
    sw, sh = src.size
    # First fit to cover 1920x1080
    scale = max(W / sw, H / sh) * zoom
    nw, nh = int(sw * scale), int(sh * scale)
    resized = src.resize((nw, nh), Image.Resampling.BILINEAR)
    left = (nw - W) // 2
    top = (nh - H) // 2
    return resized.crop((left, top, left + W, top + H))


def concat_audio_with_silence(ffmpeg_exe: str, items: list[tuple[dict, Path, float]], pad_lead: float, pad_tail: float, out_wav: Path) -> list[float]:
    """Build one continuous synchronized audio track with gentle pauses around each narration."""
    seg_files = []
    scene_durs = []
    with tempfile.TemporaryDirectory() as td:
        for idx, (sc, mp3, dur) in enumerate(items):
            total_dur = max(4.5, dur + pad_lead + pad_tail)
            scene_durs.append(total_dur)
            seg_wav = Path(td) / f"seg_{idx:02d}.wav"
            delay_ms = int(pad_lead * 1000)
            subprocess.run(
                [
                    ffmpeg_exe, "-y", "-i", str(mp3),
                    "-af", f"adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.3f},aresample=44100",
                    "-ac", "2", "-ar", "44100", str(seg_wav),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )
            seg_files.append(seg_wav)
        list_txt = Path(td) / "concat.txt"
        list_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
        subprocess.run(
            [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(out_wav)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
    return scene_durs


def main() -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    print("Step 1: Synthesizing neural voiceover narration...")
    audio_items = asyncio.run(synthesize_all_audio(ffmpeg_exe))

    print("Step 2: Building synchronized master audio track...")
    master_wav = AUDIO_DIR / "master_narration.wav"
    scene_durs = concat_audio_with_silence(ffmpeg_exe, audio_items, pad_lead=0.45, pad_tail=0.65, out_wav=master_wav)
    total_video_dur = sum(scene_durs)
    total_frames = int(round(total_video_dur * FPS))
    print(f"Total duration: {total_video_dur:.2f}s ({total_frames} frames @ {FPS} fps)")

    print("Step 3: Preparing scene images...")
    scene_imgs: list[Image.Image] = []
    for sc, _, _ in audio_items:
        if sc["type"] in ("title", "outro"):
            scene_imgs.append(render_title_card(sc))
        else:
            p = SHOTS / sc["file"]
            img = Image.open(p).convert("RGB")
            scene_imgs.append(img)

    print(f"Step 4: Encoding 1080p H.264 MP4 -> {OUT_MP4} ...")
    ff_proc = subprocess.Popen(
        [
            ffmpeg_exe, "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(master_wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "21",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    fade_frames = int(FPS * 0.4)
    prev_last_frame: Image.Image | None = None
    frames_written = 0

    try:
        for idx, (sc, _, _) in enumerate(audio_items):
            dur = scene_durs[idx]
            n_frames = max(1, int(round(dur * FPS)))
            src = scene_imgs[idx]
            is_title = sc["type"] in ("title", "outro")
            z0, z1 = sc.get("zoom", (1.0, 1.0))

            for f in range(n_frames):
                t = f / max(1, n_frames - 1)
                # Smooth ease-in-out zoom
                ease = 0.5 - 0.5 * math.cos(math.pi * t)
                z = z0 + (z1 - z0) * ease
                frame = src if (is_title and abs(z - 1.0) < 1e-4) else ken_burns_frame(src, z)
                global_progress = (frames_written + 1) / max(1, total_frames)
                frame = draw_overlays(frame, sc["chapter"], sc["caption"], global_progress, is_title=is_title)

                # Crossfade smoothly from previous scene
                if prev_last_frame is not None and f < fade_frames:
                    alpha = (f + 1) / fade_frames
                    frame = Image.blend(prev_last_frame, frame, alpha)

                ff_proc.stdin.write(frame.tobytes())
                frames_written += 1

            prev_last_frame = frame
            print(f"  Rendered scene {idx+1}/{len(audio_items)}: {sc['id']} ({dur:.1f}s)")

        ff_proc.stdin.close()
        stderr = ff_proc.stderr.read().decode("utf-8", errors="replace")
        ret = ff_proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed ({ret}): {stderr[-800:]}")
    except Exception:
        ff_proc.kill()
        raise

    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\nDONE! Saved: {OUT_MP4}")
    print(f"Size: {size_mb:.2f} MB | Duration: {total_video_dur:.1f}s | Frames: {frames_written}")

    # Print chapter timestamps
    print("\n--- Chapters ---")
    cur = 0.0
    for sc, dur in zip(SCENES, scene_durs):
        mm, ss = divmod(int(cur), 60)
        print(f"  {mm:02d}:{ss:02d}  {sc['chapter']}")
        cur += dur


if __name__ == "__main__":
    main()

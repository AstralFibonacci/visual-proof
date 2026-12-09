#!/usr/bin/env python3
"""visual-proof: screenshots and narrated screen recordings for coding agents.

  python3 scripts/vp.py shot   <url-or-file> [--mobile] [--full] [--selector CSS] [--dark]
  python3 scripts/vp.py record <flow.json>   [--voice auto|say|espeak|openai|elevenlabs|fish|none]

Needs: Python 3.9+, the playwright package + its Chromium, and ffmpeg. See README.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

DESKTOP = {"width": 1280, "height": 800}
MOBILE = {"width": 390, "height": 844}


# ---------- helpers ----------

def die(msg: str) -> None:
    print(f"visual-proof: {msg}", file=sys.stderr)
    sys.exit(1)


def need(binary: str) -> None:
    if not shutil.which(binary):
        die(f"'{binary}' not found on PATH. Install it first (see README).")


def to_url(target: str, base: Path | None = None) -> str:
    if re.match(r"^[a-z]+://", target):
        return target
    p = Path(target)
    if not p.is_absolute() and base is not None:
        p = base / p
    p = p.resolve()
    if not p.exists():
        die(f"file not found: {p}")
    return p.as_uri()


def slugify(text: str) -> str:
    s = re.sub(r"^[a-z]+://", "", text.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or "proof")[-40:].strip("-")


def out_path(explicit: str | None, slug: str, ext: str) -> Path:
    if explicit:
        p = Path(explicit)
    else:
        root = Path(os.getenv("VP_OUT_DIR") or Path(tempfile.gettempdir()) / "visual-proof")
        p = root / f"{slug}-{datetime.now():%H%M%S}.{ext}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        die(f"command failed: {' '.join(cmd[:6])} ...\n{r.stderr[-1500:]}")


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        stdout=subprocess.PIPE, text=True,
    )
    return float(r.stdout.strip() or 0)


def open_page(page, url: str) -> None:
    """Load a page. Busy sites (analytics, polling) never go network-idle, so fall back to 'load'."""
    try:
        page.goto(url, wait_until="networkidle", timeout=15000)
    except Exception:
        page.goto(url, wait_until="load", timeout=45000)


def load_playwright():
    try:
        from playwright.sync_api import sync_playwright  # noqa
    except ImportError:
        die("Playwright missing. Run: python3 -m pip install playwright && python3 -m playwright install chromium "
            "(inside a venv if pip refuses, see README)")
    return sync_playwright


# ---------- shot ----------

def cmd_shot(a: argparse.Namespace) -> None:
    sync_playwright = load_playwright()
    url = to_url(a.target)
    vp = dict(MOBILE if a.mobile else DESKTOP)
    if a.width:
        vp["width"] = a.width
    if a.height:
        vp["height"] = a.height
    dest = out_path(a.out, slugify(a.target) + ("-mobile" if a.mobile else ""), "png")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(
            viewport=vp,
            device_scale_factor=3 if a.mobile else 2,
            is_mobile=a.mobile,
            has_touch=a.mobile,
            color_scheme="dark" if a.dark else "light",
        )
        page = ctx.new_page()
        open_page(page, url)
        if a.hide:
            css = ",".join(s.strip() for s in a.hide.split(",") if s.strip())
            page.add_style_tag(content=f"{css}{{display:none !important}}")
        page.evaluate("() => document.activeElement && document.activeElement.blur()")  # no focus rings
        page.wait_for_timeout(a.wait)
        if a.selector:
            page.locator(a.selector).first.screenshot(path=str(dest))
        else:
            page.screenshot(path=str(dest), full_page=a.full)
        browser.close()

    print(dest)
    print(f"![{a.caption or 'Screenshot'}]({dest})")


# ---------- narration ----------

def tts_raw(provider: str, text: str, dest_stem: Path) -> Path:
    """Write raw speech for `text` and return the file path."""
    if provider == "say":
        out = dest_stem.with_suffix(".aiff")
        cmd = ["say", "-o", str(out)]
        if os.getenv("VP_SAY_VOICE"):
            cmd += ["-v", os.environ["VP_SAY_VOICE"]]
        subprocess.run(cmd + [text], check=True, capture_output=True)
        return out
    if provider == "espeak":
        out = dest_stem.with_suffix(".wav")
        subprocess.run([shutil.which("espeak-ng") or "espeak", "-s", "165", "-w", str(out), text],
                       check=True, capture_output=True)
        return out

    out = dest_stem.with_suffix(".mp3")
    if provider == "openai":
        req = urllib.request.Request(
            "https://api.openai.com/v1/audio/speech",
            data=json.dumps({
                "model": os.getenv("VP_OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
                "voice": os.getenv("VP_OPENAI_VOICE", "alloy"),
                "input": text,
                "response_format": "mp3",
            }).encode(),
            headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                     "Content-Type": "application/json"},
        )
    elif provider == "elevenlabs":
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{os.environ['ELEVENLABS_VOICE_ID']}",
            data=json.dumps({"text": text, "model_id": os.getenv("VP_ELEVENLABS_MODEL", "eleven_multilingual_v2")}).encode(),
            headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json",
                     "Accept": "audio/mpeg"},
        )
    elif provider == "fish":
        # Always send one fixed reference_id. Without it Fish picks a new random voice per clip.
        req = urllib.request.Request(
            "https://api.fish.audio/v1/tts",
            data=json.dumps({"text": text, "reference_id": os.environ["FISH_AUDIO_VOICE_ID"],
                             "format": "mp3"}).encode(),
            headers={"Authorization": f"Bearer {os.environ['FISH_AUDIO_API_KEY']}",
                     "Content-Type": "application/json",
                     "model": os.getenv("VP_FISH_MODEL", "s2-pro")},
        )
    else:
        die(f"unknown voice provider: {provider}")
    with urllib.request.urlopen(req, timeout=120) as r:
        out.write_bytes(r.read())
    return out


PAID = {
    "openai": ["OPENAI_API_KEY"],
    "elevenlabs": ["ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"],
    "fish": ["FISH_AUDIO_API_KEY", "FISH_AUDIO_VOICE_ID"],
}


def free_provider() -> str:
    if shutil.which("say"):
        return "say"
    if shutil.which("espeak-ng") or shutil.which("espeak"):
        return "espeak"
    return "none"


def pick_provider(choice: str) -> str:
    """Paid voices run only when asked for by name (--voice or VP_VOICE). 'auto' stays free."""
    if choice == "auto":
        choice = os.getenv("VP_VOICE", "auto")
    if choice == "auto":
        return free_provider()
    missing = [k for k in PAID.get(choice, []) if not os.getenv(k)]
    if missing:
        print(f"visual-proof: --voice {choice} needs {', '.join(missing)}. Using the free voice.", file=sys.stderr)
        return free_provider()
    return choice


USED: set[str] = set()


def narrate(provider: str, text: str, work: Path, i: int, tempo: float) -> Path | None:
    raw = None
    for prov in dict.fromkeys([provider, free_provider()]):
        if prov == "none":
            break
        try:
            raw = tts_raw(prov, text, work / f"vo-raw-{i}")
            USED.add(prov)
            break
        except Exception as e:  # network, quota, bad key: fall back instead of crashing the recording
            print(f"visual-proof: {prov} voice failed ({str(e)[:120]}). Trying the next voice.", file=sys.stderr)
    if raw is None:
        return None
    clean = work / f"vo-{i}.wav"
    # Trim dead air at the start, long gaps inside, then speed up without changing pitch.
    af = (
        "silenceremove=start_periods=1:start_threshold=-45dB:"
        "stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.12,"
        f"atempo={tempo}"
    )
    run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af, "-ar", "44100", "-ac", "2", str(clean)])
    return clean


# ---------- record ----------

CURSOR_JS = """
(() => {
  if (window.__vpCursor) return;
  const add = () => {
    const c = document.createElement('div');
    c.id = '__vp_cursor';
    c.style.cssText = 'position:fixed;left:-40px;top:-40px;width:22px;height:22px;border-radius:50%;' +
      'background:rgba(255,80,60,.35);border:2px solid rgba(255,80,60,.95);z-index:2147483647;' +
      'pointer-events:none;opacity:0;transform:translate(-50%,-50%);transition:left .35s ease,top .35s ease,transform .12s,opacity .2s';
    document.documentElement.appendChild(c);
    window.__vpCursor = c;
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();
"""


def move_cursor(page, selector: str) -> None:
    box = page.locator(selector).first.bounding_box()
    if not box:
        return
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.evaluate(
        "([x,y]) => { const c = window.__vpCursor; if (c) { c.style.left = x + 'px'; c.style.top = y + 'px'; c.style.opacity = '1'; } }",
        [x, y],
    )
    page.wait_for_timeout(420)


def pulse(page) -> None:
    page.evaluate("() => { const c = window.__vpCursor; if (c) { c.style.transform='translate(-50%,-50%) scale(.6)';"
                  " setTimeout(() => c.style.transform='translate(-50%,-50%)', 140); } }")


def do_step(page, step: dict, base: Path) -> None:
    (kind, val), = step.items()
    if kind == "goto":
        open_page(page, to_url(val, base))
    elif kind == "click":
        move_cursor(page, val)
        pulse(page)
        page.locator(val).first.click()
    elif kind == "type":
        sel, text = val
        move_cursor(page, sel)
        page.locator(sel).first.click()
        page.locator(sel).first.press_sequentially(text, delay=55)
    elif kind == "press":
        sel, key = val
        page.locator(sel).first.press(key)
    elif kind == "hover":
        move_cursor(page, val)
        page.locator(val).first.hover()
    elif kind == "scroll":
        page.mouse.wheel(0, int(val))
    elif kind == "wait":
        page.wait_for_timeout(int(val))
    else:
        die(f"unknown step '{kind}'. Use goto, click, type, press, hover, scroll or wait.")
    page.wait_for_timeout(250)


def cmd_record(a: argparse.Namespace) -> None:
    need("ffmpeg")
    need("ffprobe")
    sync_playwright = load_playwright()
    flow_path = Path(a.flow).resolve()
    flow = json.loads(flow_path.read_text())
    base = flow_path.parent
    scenes = flow["scenes"]
    vp = flow.get("viewport", DESKTOP)
    vp = {"width": vp["width"] // 2 * 2, "height": vp["height"] // 2 * 2}  # libx264 wants even sizes
    provider = "none" if a.silent else pick_provider(a.voice)
    narrated = provider != "none" and any(s.get("say") for s in scenes)
    dest = out_path(a.out, slugify(flow.get("name") or flow_path.stem), "mp4")
    work = Path(tempfile.mkdtemp(prefix="vp-"))

    # 1) Drive the browser and log when each scene starts and ends.
    marks = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport=vp, record_video_dir=str(work), record_video_size=vp,
                                  color_scheme=flow.get("color_scheme", "light"))
        ctx.add_init_script(CURSOR_JS)
        page = ctx.new_page()
        page.set_default_timeout(10000)
        t0 = time.monotonic()
        open_page(page, to_url(flow["url"], base))
        page.wait_for_timeout(500)
        for s in scenes:
            start = time.monotonic() - t0
            for step in s.get("steps", []):
                try:
                    do_step(page, step, base)
                except Exception as e:
                    browser.close()
                    first = str(e).strip().splitlines()[0][:200] if str(e).strip() else type(e).__name__
                    die(f"scene {len(marks) + 1}, step {json.dumps(step)} failed: {first}\n"
                        "Check the selector exists and is visible (tip: add ':visible', e.g. 'input[name=q]:visible').")
            page.wait_for_timeout(int(s.get("hold", 700)))
            marks.append((start, time.monotonic() - t0))
        video = Path(page.video.path())
        ctx.close()
        browser.close()

    raw_len = duration(video)
    # The video clock starts a moment before t0, so marks run slightly early. Cutting early is safe:
    # each scene ends on its own static hold and never bleeds into the next scene's first move.

    # 2) Build each scene: narration length drives the clip length.
    parts = []
    for i, (s, (start, end)) in enumerate(zip(scenes, marks)):
        end = min(end, raw_len) if raw_len else end
        seg = max(end - start, 0.2)
        voice = narrate(provider, s["say"], work, i, a.tempo) if narrated and s.get("say") else None
        if voice:
            target = duration(voice) + 0.3
            speed = min(max(seg / target, 1.0), a.speed)  # never slow-mo, never faster than --speed
        else:
            speed = a.speed
            target = seg / speed
        vid_len = seg / speed
        final = max(target, vid_len)
        freeze = max(final - vid_len, 0)
        vf = (f"setpts=(PTS-STARTPTS)/{speed:.4f},"
              f"tpad=stop_mode=clone:stop_duration={freeze:.3f},fps=30,format=yuv420p")
        clip = work / f"scene-{i}.mp4"
        cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{seg:.3f}", "-i", str(video)]
        cmd += ["-i", str(voice)] if voice else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        cmd += ["-filter_complex", f"[0:v]{vf}[v];[1:a]apad,atrim=0:{final:.3f},asetpts=PTS-STARTPTS[a]",
                "-map", "[v]", "-map", "[a]", "-t", f"{final:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(clip)]
        run(cmd)
        parts.append(clip)

    # 3) Join scenes into one QuickTime and chat friendly mp4.
    listing = work / "parts.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c", "copy", "-movflags", "+faststart", str(dest)])

    if a.gif:
        gif = dest.with_suffix(".gif")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(dest), "-vf",
             "fps=12,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer",
             str(gif)])
        print(gif)

    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    print(dest)
    print(f"![{flow.get('name', 'Screen recording')}]({dest})")
    print(f"voice: {', '.join(sorted(USED)) or 'none (silent)'} | length: {duration(dest):.1f}s")
    if not USED:
        print("No narration. Explain the flow in 2 or 3 bullets next to the video.")


# ---------- cli ----------

def main() -> None:
    p = argparse.ArgumentParser(prog="vp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("shot", help="take one clean screenshot")
    s.add_argument("target", help="URL or local .html file")
    s.add_argument("--out")
    s.add_argument("--mobile", action="store_true", help="390x844 phone viewport")
    s.add_argument("--full", action="store_true", help="full page instead of the viewport")
    s.add_argument("--selector", help="crop to this element")
    s.add_argument("--hide", help="comma separated selectors to hide (cookie banners, chat widgets)")
    s.add_argument("--dark", action="store_true")
    s.add_argument("--width", type=int)
    s.add_argument("--height", type=int)
    s.add_argument("--wait", type=int, default=400, help="ms to wait before capture")
    s.add_argument("--caption")
    s.set_defaults(func=cmd_shot)

    r = sub.add_parser("record", help="record a flow file as an mp4, narrated when a voice is available")
    r.add_argument("flow", help="flow .json file")
    r.add_argument("--out")
    r.add_argument("--voice", default="auto", choices=["auto", "say", "espeak", "openai", "elevenlabs", "fish", "none"])
    r.add_argument("--silent", action="store_true", help="skip narration")
    r.add_argument("--speed", type=float, default=2.0, help="max video speed-up (default 2x)")
    r.add_argument("--tempo", type=float, default=1.25, help="narration speed-up, pitch kept (default 1.25)")
    r.add_argument("--gif", action="store_true", help="also write a small GIF preview")
    r.add_argument("--keep", action="store_true", help="keep the temp folder")
    r.set_defaults(func=cmd_record)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()

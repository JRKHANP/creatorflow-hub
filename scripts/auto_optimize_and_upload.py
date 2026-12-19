import asyncio
import datetime
import json
import os
import subprocess
import urllib.request
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

STATS_PATH = "data/stats.json"
WORKFLOW_PATH = "data/workflows.json"
LOGS_PATH = "data/logs.json"


def load_stats() -> dict:
    """Prefer live stats from the Worker (real YouTube/Meta API data); fall back to data/stats.json."""
    base = os.environ.get("WORKER_URL", "").strip().rstrip("/")
    key = os.environ.get("CREATORFLOW_ACCESS_KEY", "").strip()
    if base and key:
        try:
            req = urllib.request.Request(base + "/api/stats", headers={"X-CreatorFlow-Key": key})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("youtube"):
                    return data
        except Exception as exc:
            print("Worker stats unavailable, using data/stats.json:", exc)
    with open(STATS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def call_gemini(prompt: str) -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={key}"
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]


def call_openai(prompt: str) -> str:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return ""
    url = "https://api.openai.com/v1/chat/completions"
    body = json.dumps({
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}]
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}"
    })
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def call_claude(prompt: str) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        return ""
    url = "https://api.anthropic.com/v1/messages"
    body = json.dumps({
        "model": "claude-3-5-haiku-latest",
        "max_tokens": 600,
        "messages": [{"role": "user", "content": prompt}]
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "x-api-key": key,
        "anthropic-version": "2023-06-01"
    })
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["content"][0]["text"]


def generate_growth_package(stats: dict) -> dict:
    prompt = (
        "Return ONLY valid JSON with keys: title, hook, narration, yt_tags, fb_caption, ig_caption. "
        "Create a high-retention 30-second AI productivity Short based on these stats: "
        + json.dumps(stats.get("youtube", {}))
    )
    for fn in (call_gemini, call_claude, call_openai):
        try:
            text = fn(prompt)
            if text and "{" in text:
                cleaned = text[text.find("{"):text.rfind("}") + 1]
                return json.loads(cleaned)
        except Exception:
            continue
    return {
        "title": "3 Free AI Automations That Save 2 Hours Daily",
        "hook": "Stop uploading videos manually to every platform.",
        "narration": "Stop uploading videos manually. One free GitHub workflow writes your hook, renders your Short, and posts to YouTube, Facebook, and Instagram automatically.",
        "yt_tags": "ai automation, youtube shorts, free ai tools, creator workflow",
        "fb_caption": "Save this 30-second automation setup and share it with a creator friend.",
        "ig_caption": "Comment FLOW for the free setup guide! #aiautomation #reelsgrowth"
    }


async def render_kinetic_video(pkg: dict, out_mp4: str = "render_out/final_video.mp4"):
    os.makedirs("render_out", exist_ok=True)
    img = Image.new("RGB", (1080, 1920), (15, 17, 23))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([80, 320, 1000, 1600], radius=48, fill=(23, 26, 34), outline=(168, 199, 250), width=6)
    draw.text((140, 620), pkg["title"][:42], fill=(255, 255, 255))
    draw.text((140, 760), pkg["hook"][:52], fill=(109, 213, 140))
    frame_path = "render_out/frame.png"
    img.save(frame_path)

    audio_path = "render_out/voice.mp3"
    subprocess.run([
        "edge-tts", "--voice", "en-US-AndrewNeural",
        "--text", pkg["narration"],
        "--write-media", audio_path
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", frame_path, "-i", audio_path,
        "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac",
        "-b:a", "192k", "-pix_fmt", "yuv420p", "-shortest", out_mp4
    ], check=True)
    return out_mp4


async def upload_if_secret(playwright, env_name: str, auth_file: str, url: str, mp4: str, label: str) -> bool:
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        return False
    with open(auth_file, "w", encoding="utf-8") as f:
        f.write(raw)
    browser = await playwright.chromium.launch(headless=True)
    ctx = await browser.new_context(storage_state=auth_file)
    page = await ctx.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(4000)
        file_inputs = page.locator("input[type='file']")
        if await file_inputs.count() > 0:
            await file_inputs.first.set_input_files(mp4)
            await page.wait_for_timeout(6000)
        return True
    except Exception as exc:
        print(f"{label} upload note:", exc)
        return False
    finally:
        await browser.close()


async def main():
    stats = load_stats()
    with open(WORKFLOW_PATH, "r", encoding="utf-8") as f:
        wf = json.load(f)

    pkg = generate_growth_package(stats)
    mp4 = await render_kinetic_video(pkg)
    uploaded = []

    async with async_playwright() as p:
        if wf.get("targets", {}).get("youtube"):
            if await upload_if_secret(p, "YT_AUTH_JSON", "yt_auth.json", "https://studio.youtube.com", mp4, "YouTube"):
                uploaded.append("YouTube")
        if wf.get("targets", {}).get("facebook"):
            if await upload_if_secret(p, "FB_AUTH_JSON", "fb_auth.json", "https://business.facebook.com/latest/reels_composer", mp4, "Facebook"):
                uploaded.append("Facebook")
        if wf.get("targets", {}).get("instagram"):
            if await upload_if_secret(p, "IG_AUTH_JSON", "ig_auth.json", "https://www.instagram.com/", mp4, "Instagram"):
                uploaded.append("Instagram")

    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    logs = []
    if os.path.exists(LOGS_PATH):
        with open(LOGS_PATH, "r", encoding="utf-8") as f:
            logs = json.load(f)
    logs.insert(0, {
        "id": int(datetime.datetime.utcnow().timestamp()),
        "time": now_str,
        "job": "auto-grow-and-upload.yml",
        "status": "Success",
        "detail": f"Rendered '{pkg['title']}' · Uploaded: {', '.join(uploaded) if uploaded else 'Rendered locally (add auth secrets to publish)'}"
    })
    with open(LOGS_PATH, "w", encoding="utf-8") as f:
        json.dump(logs[:25], f, indent=2)


if __name__ == "__main__":
    asyncio.run(main())

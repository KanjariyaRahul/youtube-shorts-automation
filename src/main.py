from __future__ import annotations

import os
import asyncio
import re
import json
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import requests
import edge_tts
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
WORK.mkdir(exist_ok=True)
OUTPUT.mkdir(exist_ok=True)

CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()
CHANNEL_ID = os.getenv("YOUTUBE_CHANNEL_ID", "UCXg85Tkaa2FpTIKQcxDm2Cw").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

def require_secrets():
    missing = [name for name, value in {
        "GOOGLE_CLIENT_ID": CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": CLIENT_SECRET,
        "GOOGLE_REFRESH_TOKEN": REFRESH_TOKEN,
        "GEMINI_API_KEY": GEMINI_API_KEY,
    }.items() if not value]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))


def _nature_fallback_topic(reason: str):
    """Safe evergreen nature topic used only when live research/AI is unavailable."""
    print("WARNING: Using evergreen nature fallback. Reason: " + reason)
    return {
        "relevant": True,
        "trend": "Evergreen nature and wildlife story (live trend unavailable)",
        "title_hi": "जंगल की दुनिया में छिपे अद्भुत राज",
        "query": "forest wildlife animals",
        "hi": [
            "जंगल सिर्फ पेड़ों का समूह नहीं, बल्कि एक पूरी जीवित दुनिया है।",
            "यहाँ छोटे कीड़ों से लेकर बड़े जानवरों तक, हर जीव की अपनी भूमिका होती है।",
            "पेड़ भोजन और आश्रय देते हैं, जबकि जीव जंगल के प्राकृतिक संतुलन को बनाए रखने में मदद करते हैं।",
            "एक प्रजाति कम होने से कई दूसरी प्रजातियों पर भी असर पड़ सकता है।",
            "इसलिए जंगलों और उनमें रहने वाले हर जीव की रक्षा करना बेहद ज़रूरी है।",
        ],
        "tags": ["nature", "wildlife", "forest", "animals", "environment"],
        "news_sources": [],
    }


def fetch_trending_nature_topic():
    """Create a nature-only Hindi script; retry transient failures and never switch content category."""
    trend_items = []
    trends_url = "https://trends.google.com/trending/rss?geo=IN"
    headers = {"User-Agent": "FunWildYouTubeAutomation/1.0 (trend discovery)"}

    # Google Trends can occasionally stall. Retry before using the evergreen fallback.
    for attempt in range(1, 4):
        try:
            response = requests.get(trends_url, headers=headers, timeout=(15, 45))
            response.raise_for_status()
            root = ET.fromstring(response.content)
            ns = {"ht": "https://trends.google.com/trending/rss"}
            for item in root.findall("./channel/item"):
                headline = (item.findtext("title") or "").strip()
                if not headline:
                    continue
                related_news = []
                for news in item.findall("ht:news_item", ns)[:4]:
                    news_title = (news.findtext("ht:news_item_title", default="", namespaces=ns) or "").strip()
                    news_url = (news.findtext("ht:news_item_url", default="", namespaces=ns) or "").strip()
                    news_source = (news.findtext("ht:news_item_source", default="", namespaces=ns) or "").strip()
                    if news_title:
                        related_news.append({"title": news_title, "source": news_source, "url": news_url})
                trend_items.append({"trend": headline, "news": related_news})
            break
        except (requests.RequestException, ET.ParseError) as exc:
            print(f"Google Trends attempt {attempt}/3 failed: {exc}")
            if attempt < 3:
                time.sleep(attempt * 5)

    if not trend_items:
        return _nature_fallback_topic("Google Trends RSS unavailable or empty after 3 attempts")

    prompt = (
        "You are the research editor for FunWild, an India-focused nature and wildlife YouTube Shorts channel. "
        "Choose ONE item only from the supplied CURRENT Google Trends India list. It must directly concern "
        "nature, wildlife, animals, biodiversity, forests, oceans, environment, climate, weather, or conservation. "
        "Do not force unrelated celebrity, sport, politics, film, or general news into a nature story. "
        "If no item is genuinely relevant, return relevant=false. Use related news headlines only as context; "
        "do not invent facts, numbers, sightings, causes, or claims. If evidence is too thin, return relevant=false. "
        "For a relevant item, create an original Hindi narration for a 20-35 second Short, with exactly 5 concise "
        "spoken lines, a strong hook, accurate factual value, and a memorable closing. "
        "Return ONLY JSON with schema: "
        '{"relevant":true,"trend":"exact selected trend","title_hi":"short Hindi title",'
        '"query":"3-6 specific English words for matching nature footage",'
        '"hi":["line 1","line 2","line 3","line 4","line 5"],'
        '"tags":["tag1","tag2","tag3"]}. '
        'If none is suitable, return {"relevant":false,"reason":"..."}. '
        "Current date: " + datetime.now(timezone.utc).strftime("%Y-%m-%d") + ". "
        "Google Trends India candidates: " + json.dumps(trend_items, ensure_ascii=False)
    )
    api_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"
    last_error = "Gemini did not return a usable response"

    # Gemini sometimes times out even when the workflow and OAuth are healthy.
    for attempt in range(1, 4):
        try:
            gemini_response = requests.post(
                api_url,
                headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.55},
                },
                timeout=(20, 180),
            )
            gemini_response.raise_for_status()
            payload = gemini_response.json()
            text_output = "".join(
                part.get("text", "")
                for part in payload["candidates"][0]["content"]["parts"]
            ).strip()
            topic = json.loads(text_output)

            if topic.get("relevant") is not True:
                return _nature_fallback_topic(
                    str(topic.get("reason", "No suitable nature trend in today's India trends"))
                )
            required = ("trend", "title_hi", "query", "hi", "tags")
            if any(not topic.get(key) for key in required):
                raise ValueError("Gemini topic is missing required fields")
            if not isinstance(topic["hi"], list) or len(topic["hi"]) != 5:
                raise ValueError("Gemini must provide exactly five Hindi narration lines")
            topic["hi"] = [str(line).strip() for line in topic["hi"]]
            topic["tags"] = [
                str(tag).strip().lower().replace(" ", "")
                for tag in topic["tags"] if str(tag).strip()
            ][:10]
            if not topic["tags"]:
                topic["tags"] = ["nature", "wildlife", "environment"]
            topic["news_sources"] = [
                news for candidate in trend_items if candidate["trend"] == topic["trend"]
                for news in candidate["news"]
            ]
            print("Selected live India nature trend: " + str(topic["trend"]))
            print("Gemini generated a fresh Hindi nature script.")
            return topic
        except (
            requests.RequestException, ValueError, KeyError, IndexError, TypeError,
            json.JSONDecodeError,
        ) as exc:
            last_error = str(exc)
            print(f"Gemini attempt {attempt}/3 failed: {last_error}")
            if attempt < 3:
                time.sleep(attempt * 10)

    return _nature_fallback_topic("Gemini unavailable after 3 attempts: " + last_error)


def make_voice(text: str, language: str, output_path: Path):
    """Generate narration with resilient Edge TTS retries and gTTS fallback."""
    edge_voices = {
        "hi": ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"],
        "gu": ["gu-IN-NiranjanNeural", "gu-IN-DhwaniNeural"],
    }.get(language)
    if not edge_voices:
        raise RuntimeError(f"No configured voice for language: {language}")

    # Edge TTS can close its websocket before returning audio. Retry with
    # another supported voice, then fall back to gTTS so one outage won't
    # abort the entire Nature Short.
    for voice in edge_voices:
        for attempt in range(1, 4):
            try:
                output_path.unlink(missing_ok=True)

                async def synthesize():
                    communicate = edge_tts.Communicate(
                        text, voice, rate="+3%", volume="+0%", pitch="+0Hz"
                    )
                    await communicate.save(str(output_path))

                asyncio.run(synthesize())
                if output_path.exists() and output_path.stat().st_size >= 1000:
                    print(f"Generated Edge neural voice: {voice}")
                    return
                raise RuntimeError("Edge TTS returned an empty or invalid audio file.")
            except Exception as exc:
                print(f"Edge TTS voice {voice}, attempt {attempt}/3 failed: {exc}")
                output_path.unlink(missing_ok=True)
                if attempt < 3:
                    time.sleep(attempt * 3)

    try:
        from gtts import gTTS
        output_path.unlink(missing_ok=True)
        gTTS(text=text, lang=language, slow=False).save(str(output_path))
        if output_path.exists() and output_path.stat().st_size >= 1000:
            print("Generated fallback narration with gTTS.")
            return
        raise RuntimeError("gTTS returned an empty or invalid audio file.")
    except Exception as exc:
        output_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"All narration providers failed for language {language}; "
            f"Edge TTS voices={edge_voices}; gTTS error={exc}"
        ) from exc


def run(cmd):
    result = subprocess.run(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        print("COMMAND FAILED:", " ".join(str(part) for part in cmd))
        print("COMMAND STDERR (last 12000 characters):")
        print(result.stderr[-12000:])
        print("COMMAND STDOUT (last 3000 characters):")
        print(result.stdout[-3000:])
        raise RuntimeError(f"Command failed with exit code {result.returncode}")

def get_commons_video(query: str, dest_dir: Path, count: int = 4):
    """Find and download relevant openly licensed nature video clips from Commons."""
    # Topic-specific searches come first. If Commons has no matching video for
    # a narrow topic, broaden to nature-only searches rather than failing or
    # silently switching to still images.
    search_terms = list(dict.fromkeys([
        query,
        query + " video",
        "wildlife video",
        "nature video",
        "forest video",
        "animal video",
        "bird video",
        "ocean video",
        "waterfall video",
    ]))
    nature_words = {
        "nature", "wildlife", "forest", "animal", "animals", "bird", "birds",
        "ocean", "sea", "river", "waterfall", "mountain", "tree", "trees",
        "plant", "plants", "flower", "flowers", "jungle", "lake", "reef",
        "insect", "insects", "elephant", "tiger", "lion", "deer", "whale",
        "dolphin", "penguin", "eagle", "butterfly", "snake", "bear",
    }
    headers = {"User-Agent": "FunWildYouTubeAutomation/1.0 (video sourcing)"}
    candidates, seen_titles = [], set()
    for term in search_terms:
        try:
            response = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query", "format": "json", "generator": "search",
                    "gsrsearch": term, "gsrnamespace": 6, "gsrlimit": 100,
                    "prop": "imageinfo", "iiprop": "url|mime|extmetadata",
                },
                headers=headers, timeout=45,
            )
            response.raise_for_status()
            pages = response.json().get("query", {}).get("pages", {})
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                title, url = page.get("title", "Commons video"), info.get("url", "")
                mime = info.get("mime", "").lower()
                if not url or title in seen_titles or not mime.startswith("video/"):
                    continue
                seen_titles.add(title)
                meta = info.get("extmetadata", {})
                def plain(key):
                    return re.sub(r"<[^>]+>", "", str(meta.get(key, {}).get("value", ""))).strip()
                title_words = {w.lower() for w in re.findall(r"[a-z]{3,}", title)}
                relevance = len(
                    {w.lower() for w in re.findall(r"[a-z]{3,}", query)} & title_words
                )
                nature_match = bool(title_words & nature_words)
                if relevance == 0 and not nature_match:
                    continue
                candidates.append({
                    "url": url, "title": title, "relevance": relevance,
                    "artist": plain("Artist") or plain("Credit") or "Unknown",
                    "license": plain("LicenseShortName") or "See source page",
                    "page_url": "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_")),
                })
        except (requests.RequestException, ValueError) as exc:
            print(f"Commons search failed for '{term}': {exc}")
    if not candidates:
        raise RuntimeError(
            "Wikimedia Commons returned no relevant nature video files after "
            "topic-specific and broad nature searches. No still-image slideshow was used."
        )

    candidates.sort(key=lambda item: item["relevance"], reverse=True)
    dest_dir.mkdir(parents=True, exist_ok=True)
    downloaded, errors = [], []
    for item in candidates:
        if len(downloaded) >= count:
            break
        dest = dest_dir / f"clip_{len(downloaded) + 1:02d}.mp4"
        try:
            with requests.get(
                item["url"].split("?")[0], stream=True, timeout=90,
                headers={**headers, "Referer": "https://commons.wikimedia.org/"},
            ) as response:
                response.raise_for_status()
                with dest.open("wb") as out:
                    for chunk in response.iter_content(1024 * 1024):
                        if chunk:
                            out.write(chunk)
            if not dest.exists() or dest.stat().st_size == 0:
                raise RuntimeError("Downloaded file is empty")
            item["local_path"] = dest
            downloaded.append(item)
        except (requests.RequestException, OSError, RuntimeError) as exc:
            errors.append(f"{item['title']}: {exc}")
            dest.unlink(missing_ok=True)
    if not downloaded:
        raise RuntimeError(
            "Commons found nature videos but none could be downloaded. "
            + "; ".join(errors[:5])
        )
    print(f"Downloaded {len(downloaded)} relevant nature video clip(s) from Wikimedia Commons.")
    return downloaded

def create_srt(lines, duration, path):
    # Divide the full voice track into readable, roughly even caption windows.
    per = duration / len(lines)
    def stamp(seconds):
        ms = int(seconds * 1000)
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    with path.open("w", encoding="utf-8") as f:
        for i, line in enumerate(lines):
            start = max(0, i * per)
            end = duration if i == len(lines) - 1 else (i + 1) * per
            f.write(f"{i+1}\n{stamp(start)} --> {stamp(end)}\n{line}\n\n")

def build_video(topic, language, day_key):
    lines = topic[language]
    voice_path = WORK / f"{language}_{day_key}.mp3"
    clips_dir = WORK / f"{language}_{day_key}_clips"
    srt_path = WORK / f"{language}_{day_key}.srt"
    output_path = OUTPUT / f"{day_key}_{language}_short.mp4"

    make_voice(" ".join(lines), language, voice_path)
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(voice_path)
    ], text=True).strip()
    audio_duration = float(probe)
    target_duration = max(15.0, min(59.0, audio_duration + 1.0))
    sources = get_commons_video(topic["query"], clips_dir, count=4)
    create_srt(lines, target_duration, srt_path)

    # Build a vertical, social-first edit: slow cinematic push-ins, stronger
    # color/clarity, short fades between shots, and large bold caption cards.
    # This is automated FFmpeg motion design, not a claim of full CapCut/3D AI editing.
    segment_duration = target_duration / len(sources)
    inputs, filters, labels = [], [], []
    for index, source in enumerate(sources):
        inputs.extend(["-stream_loop", "-1", "-i", str(source["local_path"])])
        filters.append(
            f"[{index}:v]trim=duration={segment_duration:.3f},setpts=PTS-STARTPTS,"
            "scale=1188:2112:force_original_aspect_ratio=increase,"
            "crop=1188:2112,setsar=1,"
            "zoompan=z='min(zoom+0.0009,1.10)':d=1:s=1080x1920:fps=30,"
            "eq=contrast=1.10:saturation=1.18:brightness=0.01,"
            "unsharp=7:7:0.7:5:5:0.0,"
            "fade=t=in:st=0:d=0.25,"
            f"fade=t=out:st={max(0, segment_duration - 0.25):.3f}:d=0.25,"
            "fps=30,format=yuv420p"
            f"[v{index}]"
        )
        labels.append(f"[v{index}]")
    filters.append(
        "".join(labels) + f"concat=n={len(sources)}:v=1:a=0,"
        f"subtitles='{srt_path.as_posix()}':force_style="
        "'FontName=Noto Sans,FontSize=42,Bold=1,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00101010,BorderStyle=3,BackColour=&H99000000,"
        "Outline=3,Shadow=2,Alignment=2,MarginV=260,Spacing=1'[vout]"
    )
    command = ["ffmpeg", "-y", *inputs, "-i", str(voice_path),
               "-filter_complex", ";".join(filters),
               "-map", "[vout]", "-map", f"{len(sources)}:a:0",
               "-t", f"{target_duration:.2f}",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
               "-c:a", "aac", "-b:a", "128k", "-shortest",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output_path)]
    # Map the narration track exactly once; video clips are silent sources.
    run(command)
    return output_path, sources

def youtube_client():
    creds = Credentials(
        token=None,
        refresh_token=REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        # Use the scopes already granted when this refresh token was created.
        # Re-requesting scopes during refresh can trigger invalid_scope.
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    # Do not call channels.list(mine=True) here: it requires the
    # youtube.readonly scope. Uploading a video only requires youtube.upload.
    # YouTube uploads to the channel belonging to the Google account that
    # authorized this refresh token; make sure that is the FunWild account.
    print("OAuth token refreshed. Upload destination is the authorized YouTube account.")
    return youtube

def create_thumbnail(video_path: Path, title: str, day_key: str, category: str = "NATURE") -> Path:
    """Create a 1280x720 branded thumbnail from a frame of the finished Short."""
    from PIL import Image, ImageDraw, ImageFont

    frame_path = WORK / f"thumbnail_frame_{day_key}.jpg"
    thumbnail_path = OUTPUT / f"{day_key}_thumbnail.jpg"
    run([
        "ffmpeg", "-y", "-ss", "1", "-i", str(video_path),
        "-frames:v", "1", "-vf",
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
        "-q:v", "2", str(frame_path)
    ])

    image = Image.open(frame_path).convert("RGB")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Dark lower panel keeps Hindi title readable over any footage.
    for y in range(390, 720):
        alpha = int(35 + 185 * ((y - 390) / 330))
        draw.line((0, y, 1280, y), fill=(0, 0, 0, alpha), width=1)
    draw.rounded_rectangle((42, 38, 430, 112), radius=24, fill=(255, 255, 255, 235))
    image = Image.alpha_composite(image.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(image)
    try:
        brand_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 38
        )
        title_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 66
        )
    except OSError:
        brand_font = ImageFont.load_default()
        title_font = ImageFont.load_default()

    draw.text((68, 48), f"FUNWILD  |  {category.upper()}", font=brand_font, fill=(20, 35, 55, 255))
    # Fit the title into two lines without clipping.
    words = title.replace("|", " ").split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=title_font)[2] <= 1160:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    lines = lines[:2]
    while lines and any(draw.textbbox((0, 0), line, font=title_font)[2] > 1160 for line in lines):
        title_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 48
        )
        break
    y = 475 if len(lines) == 1 else 445
    for line in lines:
        draw.text((58, y), line, font=title_font, fill=(255, 255, 255, 255),
                  stroke_width=2, stroke_fill=(0, 0, 0, 180))
        y += 92
    image.convert("RGB").save(thumbnail_path, "JPEG", quality=92, optimize=True)
    frame_path.unlink(missing_ok=True)
    print(f"Thumbnail created: {thumbnail_path}")
    return thumbnail_path


def upload(youtube, file_path, title, description, tags, thumbnail_path, category_id="15"):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": list(dict.fromkeys(tags))[:15],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    print("Uploading video metadata: title, description, hashtags and tags...")
    media = MediaFileUpload(str(file_path), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Upload progress: {int(status.progress() * 100)}%")
    video_id = response["id"]

    # Apply the generated custom thumbnail after YouTube creates the video.
    try:
        thumb_media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
        youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
        print("CUSTOM THUMBNAIL SET successfully.")
    except Exception as exc:
        # Do not lose a successful video upload if YouTube rejects thumbnail updates.
        print(f"WARNING: Video uploaded, but custom thumbnail could not be set: {exc}")

    print(f"PUBLIC VIDEO: https://www.youtube.com/watch?v={video_id}")
    return video_id

def main():
    # Restored from Actions cache: this exact slot already completed an upload.
    state_file = ROOT / ".run-state" / "completed.json"
    if state_file.exists():
        print("This workflow slot was already uploaded successfully. Skipping duplicate.")
        return
    require_secrets()
    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc + timedelta(hours=5, minutes=30)
    # Nature-only daily IST schedule: 10:00, 15:00, 19:00.
    manual_content_type = os.getenv("MANUAL_CONTENT_TYPE", "").strip().lower()
    schedule_cron = os.getenv("SCHEDULE_CRON", "").strip()
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" or manual_content_type:
        slot_type = "nature"
        print("Manual run selected: nature (Funny uploads are disabled).")
    else:
        # GitHub scheduled runs can start late. Use the cron expression that
        # triggered this run instead of relying on the runner's actual clock.
        schedule_slots = {
            "30 4 * * *": "nature",  # 10:00 IST
            "30 9 * * *": "nature",  # 15:00 IST
            "30 13 * * *": "nature", # 19:00 IST
        }
        slot_type = schedule_slots.get(schedule_cron)
        if slot_type is None:
            # Fallback for manually replayed/older scheduled events.
            slot_type = {
                10: "nature",
                15: "nature",
                19: "nature",
            }.get(now_ist.hour)
        if slot_type is None:
            raise RuntimeError(
                f"Unknown scheduled trigger '{schedule_cron}' at {now_ist:%H:%M} IST."
            )
        print(f"Scheduled cron '{schedule_cron}' selected content type: {slot_type}")
    is_nature_slot = slot_type == "nature"
    day_key = now_ist.strftime("%Y%m%d_%H%M")
    youtube = youtube_client()

    if is_nature_slot:
        topic = fetch_trending_nature_topic()
        print("Creating a new Hindi Nature Short from a live India trend...")
        nature_video, sources = build_video(topic, "hi", day_key)
        nature_title = topic["title_hi"] + " | Nature Facts #Shorts"
        nature_description = (
            f"{nature_title}\n\n"
            f"आज का ट्रेंड: {topic['trend']}\n\n"
            "यह Short आज के ट्रेंड से जुड़ी प्रकृति और वन्यजीव जानकारी पर आधारित है।\n"
            "ऐसे ही नए Nature Shorts के लिए FunWild को Subscribe करें।\n\n"
            "Trend context and related news:\n" +
            "\n".join(
                f"- {item['title']} ({item['source']}) {item['url']}"
                for item in topic.get("news_sources", [])
            ) + "\n\n"
            "🎬 Footage credits (Wikimedia Commons):\n" +
            "\n".join(
                f"- {item['title']} | {item['artist']} | {item['license']} | {item['page_url']}"
                for item in sources
            ) + "\n\n"
            "#FunWild #Shorts #Nature #Wildlife #NatureFacts"
        )
        nature_tags = list(dict.fromkeys(
            topic["tags"] + ["funwild", "nature facts", "wild animals", "hindi facts", "youtube shorts"]
        ))
        nature_thumbnail = create_thumbnail(nature_video, topic["title_hi"], day_key, "NATURE")
        video_id = upload(youtube, nature_video, nature_title, nature_description,
                          nature_tags, nature_thumbnail, category_id="15")
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps({"video_id": video_id, "title": nature_title}, ensure_ascii=False), encoding="utf-8")
    else:
        raise RuntimeError("Funny content is disabled. This automation only creates Nature Shorts.")


if __name__ == "__main__":
    main()

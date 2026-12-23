from __future__ import annotations

import os
import re
import json
import math
import random
import subprocess
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import requests
from gtts import gTTS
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

# Evergreen, low-risk nature and animal facts. Each topic has original narration
# in both languages; the date rotates through the list so daily runs differ.
TOPICS = [
    {
        "query": "beautiful forest wildlife nature",
        "gu": ["જંગલ પૃથ્વીનું કુદરતી સંતુલન જાળવવામાં મોટી ભૂમિકા ભજવે છે.", "વૃક્ષો કાર્બન ડાયોક્સાઇડ શોષે છે અને ઓક્સિજન છોડે છે.", "જંગલ અનેક પક્ષીઓ, પ્રાણીઓ અને જીવજંતુઓનું ઘર છે.", "જૈવવિવિધતા વધે ત્યારે કુદરતી પરિસ્થિતિતંત્ર વધુ મજબૂત બને છે.", "પ્રકૃતિનું રક્ષણ કરવું એટલે આપણા ભવિષ્યનું રક્ષણ કરવું."],
        "hi": ["जंगल धरती के प्राकृतिक संतुलन को बनाए रखने में बड़ी भूमिका निभाते हैं।", "पेड़ कार्बन डाइऑक्साइड लेते हैं और ऑक्सीजन छोड़ते हैं।", "जंगल अनगिनत पक्षियों, जानवरों और कीटों का घर हैं।", "जैव विविधता से प्राकृतिक पारिस्थितिकी तंत्र मजबूत बनता है।", "प्रकृति की रक्षा करना हमारे भविष्य की रक्षा करना है।"],
        "title_gu": "જંગલ વિશેની 5 રસપ્રદ વાતો 🌳",
        "title_hi": "जंगल के बारे में 5 रोचक बातें 🌳",
        "tags": ["nature", "wildlife", "forest", "facts", "shorts"]
    },
    {
        "query": "ocean underwater sea turtle fish",
        "gu": ["સમુદ્ર પૃથ્વીની સપાટીનો મોટો ભાગ આવરી લે છે.", "સમુદ્રનું પાણી હવામાન અને તાપમાનને અસર કરે છે.", "પ્રવાળ ખડકો અનેક દરિયાઈ જીવોને આશ્રય આપે છે.", "દરિયાઈ કાચબાઓ લાંબી મુસાફરી માટે જાણીતા છે.", "પ્લાસ્ટિકનો કચરો સમુદ્રમાં ન ફેંકવો એ દરેકની જવાબદારી છે."],
        "hi": ["समुद्र पृथ्वी की सतह के बहुत बड़े हिस्से में फैला है।", "समुद्र का पानी मौसम और तापमान को प्रभावित करता है।", "प्रवाल भित्तियाँ कई समुद्री जीवों को आश्रय देती हैं।", "समुद्री कछुए लंबी यात्राओं के लिए जाने जाते हैं।", "समुद्र में प्लास्टिक न फेंकना हम सबकी जिम्मेदारी है।"],
        "title_gu": "સમુદ્રની અદ્ભુત દુનિયા 🌊",
        "title_hi": "समुद्र की अद्भुत दुनिया 🌊",
        "tags": ["ocean", "sea", "animals", "facts", "shorts"]
    },
    {
        "query": "cute wild animals baby animals",
        "gu": ["પ્રાણીઓની દુનિયામાં દરેક જાતિની પોતાની ખાસિયત હોય છે.", "હાથીઓ મજબૂત સામાજિક સંબંધો માટે જાણીતા છે.", "ઘણા પક્ષીઓ અવાજ અને હાવભાવથી એકબીજા સાથે સંવાદ કરે છે.", "મધમાખીઓ પરાગણ દ્વારા છોડના જીવનચક્રમાં મદદ કરે છે.", "વન્યજીવોને તેમના કુદરતી નિવાસસ્થાનમાં સુરક્ષિત રાખવા જોઈએ."],
        "hi": ["जानवरों की दुनिया में हर प्रजाति की अपनी खास विशेषता होती है।", "हाथी अपने मजबूत सामाजिक संबंधों के लिए जाने जाते हैं।", "कई पक्षी आवाज़ और संकेतों से एक-दूसरे से संवाद करते हैं।", "मधुमक्खियाँ परागण के जरिए पौधों की मदद करती हैं।", "वन्यजीवों को उनके प्राकृतिक आवास में सुरक्षित रखना चाहिए।"],
        "title_gu": "પ્રાણીઓ વિશે 5 મજાની વાતો 🐘",
        "title_hi": "जानवरों के बारे में 5 मजेदार बातें 🐘",
        "tags": ["animals", "wildlife", "animalfacts", "shorts"]
    },
    {
        "query": "beautiful sunrise mountains nature timelapse",
        "gu": ["સૂર્યોદય સમયે આકાશના રંગોમાં સુંદર ફેરફાર જોવા મળે છે.", "વાતાવરણમાં પ્રકાશના વિખેરાવને કારણે આ રંગો દેખાય છે.", "પર્વતો સ્થાનિક હવામાન અને પાણીના પ્રવાહને અસર કરે છે.", "ઘણા નદીઓના સ્ત્રોત પર્વતીય વિસ્તારોમાં હોય છે.", "કુદરતી સ્થળોની મુલાકાત લો, પરંતુ કચરો ત્યાં ન છોડો."],
        "hi": ["सूर्योदय के समय आसमान के रंगों में सुंदर बदलाव दिखाई देता है।", "वायुमंडल में प्रकाश के बिखरने से ये रंग बनते हैं।", "पहाड़ स्थानीय मौसम और पानी के बहाव को प्रभावित करते हैं।", "कई नदियों के स्रोत पहाड़ी क्षेत्रों में होते हैं।", "प्राकृतिक जगहों पर जाएँ, लेकिन वहाँ कचरा न छोड़ें।"],
        "title_gu": "સૂર્યોદય અને પ્રકૃતિના અદ્ભુત રંગો 🌅",
        "title_hi": "सूर्योदय और प्रकृति के खूबसूरत रंग 🌅",
        "tags": ["sunrise", "nature", "mountains", "shorts"]
    },
    {
        "query": "birds flying nature slow motion",
        "gu": ["પક્ષીઓની ચાંચનો આકાર તેમના ખોરાક પ્રમાણે અલગ હોય છે.", "કેટલાક પક્ષીઓ હજારો કિલોમીટરનું સ્થળાંતર કરે છે.", "પક્ષીઓ બીજ ફેલાવવામાં અને જીવાતો નિયંત્રિત કરવામાં મદદ કરે છે.", "વૃક્ષો અને તળાવો પક્ષીઓ માટે મહત્વપૂર્ણ નિવાસસ્થાન છે.", "પક્ષીઓ માટે પાણી રાખવું નાની પણ ઉપયોગી મદદ બની શકે છે."],
        "hi": ["पक्षियों की चोंच का आकार उनके भोजन के अनुसार अलग होता है।", "कुछ पक्षी हजारों किलोमीटर तक प्रवास करते हैं।", "पक्षी बीज फैलाने और कीटों को नियंत्रित करने में मदद करते हैं।", "पेड़ और तालाब पक्षियों के लिए महत्वपूर्ण आवास हैं।", "पक्षियों के लिए पानी रखना एक छोटी लेकिन उपयोगी मदद है।"],
        "title_gu": "પક્ષીઓની દુનિયાની 5 વાતો 🐦",
        "title_hi": "पक्षियों की दुनिया की 5 बातें 🐦",
        "tags": ["birds", "nature", "birdfacts", "shorts"]
    },
]

def require_secrets():
    missing = [name for name, value in {
        "GOOGLE_CLIENT_ID": CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": CLIENT_SECRET,
        "GOOGLE_REFRESH_TOKEN": REFRESH_TOKEN,
    }.items() if not value]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def get_commons_video(query: str, dest: Path):
    """Search Wikimedia Commons broadly and download a playable video."""
    search_terms = list(dict.fromkeys([
        query,
        "nature video",
        "wildlife video",
        "forest video",
        "animals video",
        "landscape video",
        "sunrise video",
        "birds video",
    ]))
    headers = {"User-Agent": "FunWildYouTubeAutomation/1.0 (video sourcing)"}
    candidates = []
    seen_titles = set()

    for term in search_terms:
        try:
            response = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    # Do not add filetype:video here: Commons search can return
                    # zero results for that operator. Search broadly, then MIME-filter.
                    "gsrsearch": term,
                    "gsrnamespace": 6,
                    "gsrlimit": 100,
                    "gsrwhat": "text",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|extmetadata",
                },
                headers=headers,
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                print(f"Commons API error for '{term}': {payload['error']}")
                continue
            pages = payload.get("query", {}).get("pages", {})
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                title = page.get("title", "Wikimedia Commons video")
                mime = info.get("mime", "").lower()
                url = info.get("url", "")
                if title in seen_titles or not url:
                    continue
                if not (mime.startswith("video/") or mime in ("application/ogg",)):
                    continue
                seen_titles.add(title)
                meta = info.get("extmetadata", {})

                def plain(key):
                    return re.sub(
                        r"<[^>]+>", "",
                        str(meta.get(key, {}).get("value", ""))
                    ).strip()

                candidates.append({
                    "url": url,
                    "title": title,
                    "artist": plain("Artist") or plain("Credit") or "Unknown",
                    "license": plain("LicenseShortName") or "See source page",
                    "page_url": "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_")),
                })
            if candidates:
                print(f"Commons found {len(candidates)} video candidate(s) using: {term}")
        except (requests.RequestException, ValueError) as exc:
            print(f"Commons search failed for '{term}': {exc}")

    if not candidates:
        raise RuntimeError(
            "Wikimedia Commons returned no video files for the fallback searches. "
            "Check the Commons API response or use another video provider."
        )

    random.seed(datetime.now(timezone.utc).date().isoformat() + query)
    random.shuffle(candidates)
    errors = []
    for item in candidates:
        for attempt, wait_seconds in enumerate((0, 8, 20, 40), start=1):
            try:
                with requests.get(
                    item["url"].split("?")[0],
                    stream=True,
                    timeout=90,
                    headers={**headers, "Referer": "https://commons.wikimedia.org/"},
                ) as r:
                    if r.status_code == 429:
                        retry_after = r.headers.get("Retry-After")
                        delay = int(retry_after) if retry_after and retry_after.isdigit() else wait_seconds
                        if attempt < 4:
                            print(f"Commons rate-limited download; waiting {delay}s (attempt {attempt}/4)")
                            time.sleep(delay)
                            continue
                    r.raise_for_status()
                    with dest.open("wb") as out:
                        for chunk in r.iter_content(1024 * 1024):
                            if chunk:
                                out.write(chunk)
                if not dest.exists() or dest.stat().st_size == 0:
                    raise RuntimeError("Downloaded file is empty")
                print("Wikimedia Commons source: " + item["page_url"])
                return item
            except (requests.RequestException, OSError, RuntimeError) as exc:
                errors.append(f"{item['title']} (attempt {attempt}): {exc}")
                dest.unlink(missing_ok=True)
                if attempt < 4 and isinstance(exc, requests.RequestException) and getattr(exc.response, "status_code", None) == 429:
                    continue
                break
    raise RuntimeError("Commons candidates could not be downloaded: " + " | ".join(errors[:5]))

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
    video_path = WORK / f"{language}_{day_key}_source.mp4"
    srt_path = WORK / f"{language}_{day_key}.srt"
    output_path = OUTPUT / f"{day_key}_{language}_short.mp4"

    # gTTS supports Gujarati (gu) and Hindi (hi); no paid TTS API is used.
    gTTS(text=" ".join(lines), lang=language, slow=False).save(str(voice_path))
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(voice_path)
    ], text=True).strip()
    audio_duration = float(probe)
    target_duration = max(30.0, min(59.0, audio_duration + 1.0))

    source = get_commons_video(topic["query"], video_path)
    create_srt(lines, target_duration, srt_path)

    # Burn captions over a portrait crop; loop short clips to cover the narration.
    subtitle_filter = f"subtitles='{srt_path.as_posix()}':force_style='FontName=Noto Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=150'"
    run([
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(video_path), "-i", str(voice_path),
        "-t", f"{target_duration:.2f}",
        "-vf", f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,{subtitle_filter}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output_path)
    ])
    return output_path, source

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

def create_thumbnail(video_path: Path, title: str, day_key: str) -> Path:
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
    draw.rounded_rectangle((42, 38, 300, 112), radius=24, fill=(255, 255, 255, 225))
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

    draw.text((68, 48), "FunWild", font=brand_font, fill=(20, 35, 55, 255))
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

def create_cartoon_video(day_key):
    """Create a simple original 2D cartoon Short locally; not generative AI."""
    from PIL import Image, ImageDraw, ImageFont

    frames_dir = WORK / "cartoon_frames"
    frames_dir.mkdir(exist_ok=True)
    voice_path = WORK / f"cartoon_{day_key}.mp3"
    output_path = OUTPUT / f"{day_key}_cartoon_short.mp4"
    lines = [
        "चिंटू ने कहा, कल से मैं सुबह पाँच बजे उठूँगा!",
        "माँ बोली, पहले आज तो बिस्तर से उठ जा!",
        "चिंटू बोला, अलार्म तो बजा था… मैंने उसे भी सुला दिया!",
    ]
    gTTS(text=" ".join(lines), lang="hi", slow=False).save(str(voice_path))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", 40)
        capfont = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 32)
    except OSError:
        font = ImageFont.load_default()
        capfont = ImageFont.load_default()

    for i in range(200):
        im = Image.new("RGB", (720, 1280), (190, 225, 250))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 850, 720, 1280), fill=(245, 224, 190))
        d.rectangle((80, 760, 640, 900), fill=(115, 75, 55))
        d.rectangle((95, 690, 625, 805), fill=(90, 145, 205))
        bob = int(12 * math.sin(i / 7))
        d.ellipse((235, 380+bob, 485, 650+bob), fill=(245, 190, 145), outline=(55,45,40), width=8)
        d.pieslice((225, 345+bob, 495, 555+bob), 180, 360, fill=(55,45,40))
        d.ellipse((300, 485+bob, 325, 510+bob), fill=(30,30,30))
        d.ellipse((395, 485+bob, 420, 510+bob), fill=(30,30,30))
        d.arc((330, 515+bob, 395, 575+bob), 190 if i > 70 else 10, 350 if i > 70 else 165, fill=(120,40,40), width=6)
        shake = int(9 * math.sin(i * 1.8)) if i > 90 else 0
        d.ellipse((510+shake, 620, 635+shake, 745), fill=(250,90,75), outline=(55,45,40), width=7)
        d.ellipse((535+shake, 645, 610+shake, 720), fill=(255,245,210), outline=(55,45,40), width=4)
        d.line((572+shake,680,572+shake,655), fill=(30,30,30), width=5)
        d.line((572+shake,680,592+shake,690), fill=(30,30,30), width=5)
        d.text((35,55), "चिंटू और उसका अलार्म 😂", font=font, fill=(35,45,70), stroke_width=1, stroke_fill="white")
        d.rounded_rectangle((35, 1010, 685, 1200), radius=25, fill="white", outline=(45,55,75), width=4)
        caption = lines[0] if i < 65 else (lines[1] if i < 130 else lines[2])
        d.multiline_text((60, 1050), caption, font=capfont, fill=(25,35,55), spacing=10)
        im.save(frames_dir / f"frame_{i:04d}.jpg", quality=88)

    run([
        "ffmpeg", "-y", "-framerate", "10", "-i", str(frames_dir / "frame_%04d.jpg"),
        "-i", str(voice_path), "-shortest",
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output_path)
    ])
    return output_path


def main():
    require_secrets()
    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc + timedelta(hours=5, minutes=30)
    # Daily IST schedule: 08:00 funny, 10:00 nature, 13:00 funny,
    # 15:00 nature, 17:00 funny, 19:00 nature.
    manual_content_type = os.getenv("MANUAL_CONTENT_TYPE", "").strip().lower()
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" or manual_content_type in ("funny", "nature"):
        slot_type = manual_content_type
        if slot_type not in ("funny", "nature"):
            raise RuntimeError(
                "For a manual run, choose content_type as 'funny' or 'nature' "
                "in the GitHub Actions Run workflow form."
            )
        print(f"Manual run selected: {slot_type}")
    else:
        slot_type = {
            8: "funny",
            10: "nature",
            13: "funny",
            15: "nature",
            17: "funny",
            19: "nature",
        }.get(now_ist.hour)
        if slot_type is None:
            raise RuntimeError(
                f"No scheduled publishing slot configured for {now_ist:%H:%M} IST."
            )
    is_nature_slot = slot_type == "nature"
    day_key = now_ist.strftime("%Y%m%d_%H%M")
    youtube = youtube_client()

    if is_nature_slot:
        topic = TOPICS[(now_utc.timetuple().tm_yday + now_utc.hour) % len(TOPICS)]
        print("Creating the daily Hindi nature Short...")
        nature_video, source = build_video(topic, "hi", day_key)
        nature_title = topic["title_hi"] + " | Nature Facts #Shorts"
        nature_description = (
            f"{nature_title}\n\n"
            "प्रकृति और वन्यजीवों की दुनिया से जुड़ी रोचक जानकारी इस Short में देखें। "
            "ऐसे ही मजेदार और जानकारीपूर्ण वीडियो के लिए FunWild चैनल को Subscribe करें।\n\n"
            "🎬 Footage credit: " + source["title"] + "\n"
            "👤 Creator: " + source["artist"] + "\n"
            "📄 License: " + source["license"] + "\n"
            "🔗 Source: " + source["page_url"] + "\n\n"
            "#FunWild #Shorts #Nature #Wildlife #NatureFacts"
        )
        nature_tags = list(dict.fromkeys(
            topic["tags"] + ["funwild", "nature facts", "wild animals", "hindi facts", "youtube shorts"]
        ))
        nature_thumbnail = create_thumbnail(nature_video, nature_title, day_key)
        upload(youtube, nature_video, nature_title, nature_description,
               nature_tags, nature_thumbnail, category_id="15")
    else:
        print("Creating the daily Hindi funny cartoon Short...")
        cartoon_video = create_cartoon_video(day_key)
        funny_title = "चिंटू ने अलार्म को भी सुला दिया 😂 | Funny Cartoon #Shorts"
        funny_description = (
            "चिंटू सुबह जल्दी उठना चाहता था, लेकिन अलार्म के साथ क्या हुआ? 😂 "
            "देखिए यह मजेदार Hindi cartoon Short!\n\n"
            "ऐसे ही Funny Cartoon और मजेदार Shorts के लिए FunWild को Subscribe करें।\n\n"
            "#FunWild #Shorts #Funny #Cartoon #Comedy"
        )
        funny_tags = [
            "funwild", "funny", "hindi comedy", "funny cartoon", "cartoon shorts",
            "comedy video", "chintu cartoon", "hindi animation", "youtube shorts"
        ]
        funny_thumbnail = create_thumbnail(cartoon_video, "चिंटू ने अलार्म को भी सुला दिया 😂", day_key)
        upload(
            youtube, cartoon_video, funny_title, funny_description,
            funny_tags, funny_thumbnail, category_id="23"
        )


if __name__ == "__main__":
    main()

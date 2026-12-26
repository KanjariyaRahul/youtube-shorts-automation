from __future__ import annotations

import os
import asyncio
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

# Rotating bank: each of the three daily funny slots gets a different story.
FUNNY_STORIES = [
    {"title": "चिंटू ने अलार्म को भी सुला दिया 😂", "lines": ["चिंटू ने कहा, कल से मैं सुबह पाँच बजे उठूँगा!", "माँ बोली, पहले आज तो बिस्तर से उठ जा!", "चिंटू बोला, अलार्म तो बजा था… मैंने उसे भी सुला दिया!"]},
    {"title": "गोलू की डाइट का पहला दिन 😂", "lines": ["गोलू ने कहा, आज से सिर्फ हेल्दी खाना खाऊँगा!", "दोस्त बोला, तो हाथ में समोसा क्यों है?", "गोलू बोला, ये मेरी पुरानी जिंदगी को आखिरी अलविदा है!"]},
    {"title": "पप्पू का ऑनलाइन इंटरव्यू 😂", "lines": ["इंटरव्यूअर ने पूछा, आपकी सबसे बड़ी ताकत क्या है?", "पप्पू बोला, मैं दबाव में भी शांत रहता हूँ!", "तभी माँ चिल्लाई, वाई-फाई का बिल भर दे!"]},
    {"title": "चिंटू और होमवर्क का बहाना 😂", "lines": ["टीचर ने पूछा, होमवर्क कहाँ है?", "चिंटू बोला, मैम, मेरी कॉपी घर पर आराम कर रही है!", "टीचर बोली, और तुम? चिंटू बोला, मैं उसके बिना स्कूल आ गया!"]},
    {"title": "गोलू का स्मार्ट जवाब 😂", "lines": ["पापा ने पूछा, मोबाइल इतना क्यों देखते हो?", "गोलू बोला, मैं ज्ञान बढ़ा रहा हूँ!", "पापा बोले, तो स्क्रीन बंद करके बताओ क्या सीखा?"]},
    {"title": "पप्पू की सुबह वाली कसरत 😂", "lines": ["पप्पू बोला, आज से रोज दौड़ने जाऊँगा!", "दोस्त ने पूछा, कितनी दूर?", "पप्पू बोला, पहले जूते तक तो पहुँच जाऊँ!"]},
    {"title": "चिंटू का फोन वाला जुगाड़ 😂", "lines": ["माँ ने कहा, फोन रखकर पढ़ाई करो!", "चिंटू बोला, माँ मैं फोन से ही पढ़ रहा हूँ!", "माँ ने पूछा, क्या पढ़ रहे हो? बोला, बैटरी कितनी बची है!"]},
    {"title": "गोलू की याददाश्त 😂", "lines": ["दोस्त ने पूछा, तुम्हारी याददाश्त कैसी है?", "गोलू बोला, बहुत शानदार!", "दोस्त बोला, कैसे? गोलू बोला, ये तो मैं भूल ही गया!"]},
    {"title": "पप्पू और पाँच मिनट 😂", "lines": ["माँ बोली, पप्पू उठ जा, दोपहर हो गई!", "पप्पू बोला, बस पाँच मिनट और!", "माँ बोली, कल भी यही कहा था! पप्पू बोला, मैं consistency रखता हूँ!"]},
    {"title": "गोलू का होमवर्क रोबोट 😂", "lines": ["गोलू बोला, मेरा होमवर्क रोबोट करेगा!", "पापा ने पूछा, रोबोट कहाँ है?", "गोलू बोला, मैं ही तो हूँ… बस काम शुरू नहीं हुआ!"]},
    {"title": "पप्पू की चाय वाली सलाह 😂", "lines": ["दोस्त बोला, तनाव कैसे कम करते हो?", "पप्पू बोला, चाय पीकर!", "दोस्त बोला, असर होता है? पप्पू बोला, फिर दूसरी चाय पीता हूँ!"]},
    {"title": "चिंटू का गणित 😂", "lines": ["टीचर ने पूछा, दो और दो कितने?", "चिंटू बोला, चार!", "टीचर खुश हुईं। चिंटू बोला, लेकिन छुट्टी में पाँच चाहिए!"]},
    {"title": "गोलू की बचत योजना 😂", "lines": ["गोलू बोला, इस महीने पैसे बचाऊँगा!", "दोस्त ने पूछा, कैसे?", "गोलू बोला, बाहर खाना बंद… अब घर से खाना बाहर मँगवाऊँगा!"]},
    {"title": "पप्पू का फिटनेस प्लान 😂", "lines": ["पप्पू ने जिम की फीस भर दी!", "दोस्त बोला, अब रोज जाओगे?", "पप्पू बोला, नहीं, अब जिम वाले मेरे पैसों से फिट होंगे!"]},
    {"title": "चिंटू की तेज इंटरनेट स्पीड 😂", "lines": ["चिंटू बोला, मेरा इंटरनेट बहुत तेज है!", "दोस्त ने पूछा, कितना तेज?", "चिंटू बोला, वीडियो खुलने से पहले ही डेटा खत्म!"]},
    {"title": "गोलू की नींद 😂", "lines": ["माँ ने पूछा, दिनभर सोते क्यों रहते हो?", "गोलू बोला, सपने में मेहनत करता हूँ!", "माँ बोली, तो कमाई कहाँ है? गोलू बोला, सपना टूट गया!"]},
    {"title": "पप्पू का मोबाइल पासवर्ड 😂", "lines": ["दोस्त ने पूछा, फोन का पासवर्ड क्या है?", "पप्पू बोला, बहुत सीक्रेट है!", "दोस्त ने स्क्रीन देखी: 123456. पप्पू बोला, किसी को बताना मत!"]},
    {"title": "चिंटू की सफाई 😂", "lines": ["माँ बोली, कमरा साफ क्यों नहीं किया?", "चिंटू बोला, मैं चीजें वहीं रखता हूँ जहाँ मिलें!", "माँ बोली, कुछ मिल तो नहीं रहा! चिंटू बोला, इसलिए तो सब सुरक्षित है!"]},
    {"title": "गोलू का अलार्म अपडेट 😂", "lines": ["गोलू ने पाँच अलार्म लगाए!", "सुबह पाँचों बजने लगे!", "गोलू उठा और बोला, सबको snooze करके teamwork सिखा दिया!"]},
    {"title": "पप्पू की अंग्रेज़ी 😂", "lines": ["टीचर ने पूछा, इंग्लिश में पानी क्या है?", "पप्पू बोला, वाटर!", "टीचर ने पूछा, और गरम पानी? पप्पू बोला, हॉट वाटर!"]},
    {"title": "चिंटू की ऑनलाइन क्लास 😂", "lines": ["टीचर बोलीं, कैमरा ऑन करो!", "चिंटू बोला, मैम नेटवर्क कमजोर है!", "टीचर बोलीं, आवाज़ तो साफ है! चिंटू बोला, कैमरे का नेटवर्क अलग है!"]},
    {"title": "गोलू का रिमोट कंट्रोल 😂", "lines": ["पापा बोले, टीवी का रिमोट कहाँ है?", "गोलू बोला, मेरे पास नहीं!", "पापा बोले, हाथ में क्या है? गोलू बोला, ये तो रिमोट का दोस्त है!"]},
    {"title": "पप्पू की लंबी छुट्टी 😂", "lines": ["पप्पू ने बॉस से छुट्टी माँगी!", "बॉस बोला, वजह बताओ!", "पप्पू बोला, काम से इतना प्यार है कि दूर रहकर याद करना चाहता हूँ!"]},
    {"title": "चिंटू का जादुई बैग 😂", "lines": ["टीचर ने पूछा, बैग इतना भारी क्यों है?", "चिंटू बोला, इसमें किताबें हैं!", "टीचर ने खोला तो सिर्फ टिफिन था। चिंटू बोला, ज्ञान पेट से आता है!"]},
    {"title": "गोलू की सुबह की मीटिंग 😂", "lines": ["माँ बोली, सुबह जल्दी उठने की आदत डालो!", "गोलू बोला, बिल्कुल!", "माँ बोली, कल से? गोलू बोला, पहले इस फैसले पर मीटिंग होगी!"]},
    {"title": "पप्पू की यादगार खरीदारी 😂", "lines": ["पप्पू दुकान पर गया और छाता खरीदा!", "बारिश में छाता खो गया!", "दोस्त बोला, अब क्या करोगे? पप्पू बोला, बारिश बंद होने का इंतज़ार!"]},
    {"title": "चिंटू का परीक्षा टॉपर प्लान 😂", "lines": ["चिंटू बोला, इस बार टॉप करूँगा!", "दोस्त बोला, पढ़ाई शुरू की?", "चिंटू बोला, पहले टॉपर की फोटो देखकर motivation ले रहा हूँ!"]},
    {"title": "गोलू की कुकिंग क्लास 😂", "lines": ["गोलू ने कहा, आज मैं खाना बनाऊँगा!", "माँ ने पूछा, क्या बनाओगे?", "गोलू बोला, पहले ऑनलाइन देखूँगा कि गैस कैसे जलती है!"]},
    {"title": "पप्पू का नया बिज़नेस 😂", "lines": ["पप्पू बोला, मैंने नया बिज़नेस शुरू किया!", "दोस्त ने पूछा, क्या बेचते हो?", "पप्पू बोला, सपने! अभी तक एक भी ग्राहक नहीं मिला!"]},
    {"title": "चिंटू का बहादुरी टेस्ट 😂", "lines": ["दोस्त बोला, तुम डरते किससे हो?", "चिंटू बोला, किसी से नहीं!", "तभी माँ बोली, कमरे की सफाई करो! चिंटू बोला, भूत से डरता हूँ!"]},
]

def require_secrets():
    missing = [name for name, value in {
        "GOOGLE_CLIENT_ID": CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": CLIENT_SECRET,
        "GOOGLE_REFRESH_TOKEN": REFRESH_TOKEN,
    }.items() if not value]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))

def make_voice(text: str, language: str, output_path: Path):
    # Natural neural male voices; gTTS does not provide reliable voice-gender control.
    voices = {
        "hi": "hi-IN-MadhurNeural",
        "gu": "gu-IN-NiranjanNeural",
    }
    voice = voices.get(language)
    if not voice:
        raise RuntimeError(f"No configured neural voice for language: {language}")
    async def synthesize():
        communicate = edge_tts.Communicate(text, voice, rate="+3%", volume="+0%", pitch="+0Hz")
        await communicate.save(str(output_path))
    asyncio.run(synthesize())
    if not output_path.exists() or output_path.stat().st_size < 1000:
        raise RuntimeError("Neural voice generation returned an empty or invalid audio file.")
    print(f"Generated male neural voice: {voice}")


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
    """Find and download several distinct openly licensed Commons video clips."""
    # Search only for this topic. Broad fallback searches were mixing unrelated
    # animals and landscapes into the same Short.
    search_terms = list(dict.fromkeys([query, query + " video"]))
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
                candidates.append({
                    "url": url, "title": title,
                    "artist": plain("Artist") or plain("Credit") or "Unknown",
                    "license": plain("LicenseShortName") or "See source page",
                    "page_url": "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_")),
                })
        except (requests.RequestException, ValueError) as exc:
            print(f"Commons search failed for '{term}': {exc}")
    if not candidates:
        raise RuntimeError("Wikimedia Commons returned no video files for the search terms.")

    query_words = {w.lower() for w in re.findall(r"[a-z]{3,}", query)}
    for item in candidates:
        title_words = {w.lower() for w in re.findall(r"[a-z]{3,}", item["title"])}
        item["relevance"] = len(query_words & title_words)
    candidates = [item for item in candidates if item["relevance"] > 0]
    candidates.sort(key=lambda item: item["relevance"], reverse=True)
    if not candidates:
        raise RuntimeError(
            f"No relevant Commons videos matched topic '{query}'. "
            "Refusing to fill the Short with unrelated footage."
        )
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
            print("Downloaded Commons footage: " + item["page_url"])
        except (requests.RequestException, OSError, RuntimeError) as exc:
            errors.append(f"{item['title']}: {exc}")
            dest.unlink(missing_ok=True)
    if not downloaded:
        raise RuntimeError("Commons videos were found but none could be downloaded: " + " | ".join(errors[:4]))
    print(f"Using {len(downloaded)} separate video clips for the Short.")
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

def create_cartoon_video(day_key, story):
    """Create a three-scene animated Hindi comedy Short from a rotating script."""
    from PIL import Image, ImageDraw, ImageFont

    frames_dir = WORK / "cartoon_frames"
    frames_dir.mkdir(exist_ok=True)
    voice_path = WORK / f"cartoon_{day_key}.mp3"
    output_path = OUTPUT / f"{day_key}_cartoon_short.mp4"
    lines = story["lines"]
    make_voice(" ".join(lines), "hi", voice_path)
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 42)
        capfont = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 34)
    except OSError:
        title_font = ImageFont.load_default()
        capfont = ImageFont.load_default()

    # Three visually distinct scenes, with character movement and changing framing.
    for i in range(240):
        scene = min(2, i // 80)
        bob = int(13 * math.sin(i / 5))
        im = Image.new("RGB", (720, 1280), [(135, 190, 245), (255, 210, 150), (135, 205, 170)][scene])
        d = ImageDraw.Draw(im)
        if scene == 0:  # Bedroom wide shot
            d.rectangle((0, 820, 720, 1280), fill=(238, 220, 190))
            d.rectangle((70, 720, 650, 950), fill=(120, 75, 55))
            d.rounded_rectangle((95, 670, 625, 835), radius=35, fill=(75, 135, 205))
            d.rectangle((125, 625, 300, 720), fill=(245, 240, 220))
            alarm_x, alarm_y = 515 + int(8 * math.sin(i / 2)), 600
        elif scene == 1:  # Mother enters from the side
            d.rectangle((0, 900, 720, 1280), fill=(235, 205, 170))
            d.rectangle((55, 210, 665, 900), fill=(250, 235, 210))
            d.rectangle((95, 760, 625, 900), fill=(105, 70, 55))
            alarm_x, alarm_y = 530, 650
            d.ellipse((45, 430, 205, 590), fill=(110, 65, 45), outline=(40, 35, 30), width=6)
            d.ellipse((75, 475, 95, 495), fill=(25, 25, 25))
            d.ellipse((145, 475, 165, 495), fill=(25, 25, 25))
            d.arc((95, 500, 150, 550), 10, 165, fill=(100, 35, 35), width=5)
        else:  # Close-up punchline with alarm
            d.rectangle((0, 880, 720, 1280), fill=(90, 155, 120))
            d.ellipse((80, 220, 640, 790), fill=(245, 190, 145), outline=(55, 45, 40), width=9)
            d.pieslice((75, 175, 645, 620), 180, 360, fill=(45, 35, 30))
            d.ellipse((220, 430, 260, 470), fill=(25, 25, 25))
            d.ellipse((440, 430, 480, 470), fill=(25, 25, 25))
            d.arc((285, 480, 435, 610), 190, 350, fill=(120, 40, 40), width=9)
            alarm_x, alarm_y = 500, 690

        # Chintu's animated face remains the main subject in scenes 1 and 2.
        if scene < 2:
            face_x = 250 + (int(20 * math.sin(i / 8)) if scene == 1 else 0)
            d.ellipse((face_x, 330 + bob, face_x + 230, 590 + bob),
                      fill=(245, 190, 145), outline=(55, 45, 40), width=8)
            d.pieslice((face_x - 8, 295 + bob, face_x + 238, 520 + bob), 180, 360, fill=(50, 38, 32))
            d.ellipse((face_x + 62, 425 + bob, face_x + 85, 450 + bob), fill=(25, 25, 25))
            d.ellipse((face_x + 150, 425 + bob, face_x + 173, 450 + bob), fill=(25, 25, 25))
            d.arc((face_x + 88, 455 + bob, face_x + 150, 510 + bob), 10, 165, fill=(120, 40, 40), width=6)

        # Alarm clock shakes more strongly during the punchline.
        shake = int((12 if scene == 2 else 5) * math.sin(i * 1.8))
        d.ellipse((alarm_x + shake, alarm_y, alarm_x + 125 + shake, alarm_y + 125),
                  fill=(245, 75, 65), outline=(45, 35, 35), width=7)
        d.ellipse((alarm_x + 22 + shake, alarm_y + 22, alarm_x + 103 + shake, alarm_y + 103),
                  fill=(255, 245, 215), outline=(45, 35, 35), width=4)
        d.line((alarm_x + 62 + shake, alarm_y + 62, alarm_x + 62 + shake, alarm_y + 38),
               fill=(25, 25, 25), width=5)
        d.line((alarm_x + 62 + shake, alarm_y + 62, alarm_x + 83 + shake, alarm_y + 73),
               fill=(25, 25, 25), width=5)

        d.rounded_rectangle((28, 35, 690, 125), radius=22, fill=(255, 255, 255))
        d.text((48, 55), "FUNWILD 😂", font=title_font, fill=(30, 45, 70))
        caption = lines[scene]
        d.rounded_rectangle((28, 1010, 692, 1215), radius=26, fill=(15, 20, 35), outline=(255, 255, 255), width=3)
        d.multiline_text((52, 1050), caption, font=capfont, fill=(255, 255, 255), spacing=12)
        im.save(frames_dir / f"frame_{i:04d}.jpg", quality=90)

    run([
        "ffmpeg", "-y", "-framerate", "12", "-i", str(frames_dir / "frame_%04d.jpg"),
        "-i", str(voice_path), "-shortest",
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output_path)
    ])
    return output_path

def main():
    # Restored from Actions cache: this exact slot already completed an upload.
    state_file = ROOT / ".run-state" / "completed.json"
    if state_file.exists():
        print("This workflow slot was already uploaded successfully. Skipping duplicate.")
        return
    require_secrets()
    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc + timedelta(hours=5, minutes=30)
    # Daily IST schedule: 08:00 funny, 10:00 nature, 13:00 funny,
    # 15:00 nature, 17:00 funny, 19:00 nature.
    manual_content_type = os.getenv("MANUAL_CONTENT_TYPE", "").strip().lower()
    schedule_cron = os.getenv("SCHEDULE_CRON", "").strip()
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" or manual_content_type in ("funny", "nature"):
        slot_type = manual_content_type
        if slot_type not in ("funny", "nature"):
            raise RuntimeError(
                "For a manual run, choose content_type as 'funny' or 'nature' "
                "in the GitHub Actions Run workflow form."
            )
        print(f"Manual run selected: {slot_type}")
    else:
        # GitHub scheduled runs can start late. Use the cron expression that
        # triggered this run instead of relying on the runner's actual clock.
        schedule_slots = {
            "30 2 * * *": "funny",   # 08:00 IST
            "30 4 * * *": "nature",  # 10:00 IST
            "30 7 * * *": "funny",   # 13:00 IST
            "30 9 * * *": "nature",  # 15:00 IST
            "30 11 * * *": "funny", # 17:00 IST
            "30 13 * * *": "nature",# 19:00 IST
        }
        slot_type = schedule_slots.get(schedule_cron)
        if slot_type is None:
            # Fallback for manually replayed/older scheduled events.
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
                f"Unknown scheduled trigger '{schedule_cron}' at {now_ist:%H:%M} IST."
            )
        print(f"Scheduled cron '{schedule_cron}' selected content type: {slot_type}")
    is_nature_slot = slot_type == "nature"
    day_key = now_ist.strftime("%Y%m%d_%H%M")
    youtube = youtube_client()

    if is_nature_slot:
        topic = TOPICS[(now_utc.timetuple().tm_yday + now_utc.hour) % len(TOPICS)]
        print("Creating the daily Hindi nature Short...")
        nature_video, sources = build_video(topic, "hi", day_key)
        nature_title = topic["title_hi"] + " | Nature Facts #Shorts"
        nature_description = (
            f"{nature_title}\n\n"
            "प्रकृति और वन्यजीवों की दुनिया से जुड़ी रोचक जानकारी इस Short में देखें। "
            "ऐसे ही मजेदार और जानकारीपूर्ण वीडियो के लिए FunWild चैनल को Subscribe करें।\n\n"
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
        # Deterministically rotate different stories across the three daily slots.
        funny_slots = {"30 2 * * *": 0, "30 7 * * *": 1, "30 11 * * *": 2}
        if os.getenv("GITHUB_EVENT_NAME") == "schedule":
            story_number = (now_ist.date().toordinal() * 3 + funny_slots.get(schedule_cron, 0)) % len(FUNNY_STORIES)
        else:
            story_number = int(os.getenv("GITHUB_RUN_ID", "0") or 0) % len(FUNNY_STORIES)
        story = FUNNY_STORIES[story_number]
        print(f"Creating funny Short with story {story_number + 1}/{len(FUNNY_STORIES)}: {story['title']}")
        cartoon_video = create_cartoon_video(day_key, story)
        funny_title = story["title"] + " | Funny Cartoon #Shorts"
        funny_description = (
            story["title"] + " 😂\n\n"
            "देखिए FunWild का नया मजेदार Hindi cartoon Short!\\n\\n"
            "ऐसे ही Funny Cartoon और मजेदार Shorts के लिए FunWild को Subscribe करें।\\n\\n"
            "#FunWild #Shorts #Funny #Cartoon #Comedy"
        )
        funny_tags = [
            "funwild", "funny", "hindi comedy", "funny cartoon", "cartoon shorts",
            "comedy video", "chintu cartoon", "hindi animation", "youtube shorts"
        ]
        funny_thumbnail = create_thumbnail(cartoon_video, story["title"], day_key, "FUNNY")
        video_id = upload(
            youtube, cartoon_video, funny_title, funny_description,
            funny_tags, funny_thumbnail, category_id="23"
        )
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps({"video_id": video_id, "title": funny_title}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

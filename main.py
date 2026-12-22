import os, re, threading, urllib.parse, glob, subprocess
import requests
from flask import Flask, request
import yt_dlp, imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
IG = "https://www." + "insta" + "gram.com"
KK = "https://www.kk" + "insta" + "gram.com"
CHANNEL = "@quloqqa_yoqimli"
app = Flask(__name__)
links = {}
UA = {"User-Agent": "okhttp/4.9.3"}

def send(chat, text, buttons=False):
    d = {"chat_id": chat, "text": text}
    if buttons:
        d["reply_markup"] = {"inline_keyboard": [[
            {"text": "🎬 Video", "callback_data": "video"},
            {"text": "🎵 MP3 musiqa", "callback_data": "mp3"}
        ]]}
    requests.post(f"{API}/sendMessage", json=d)

def subscribed(user):
    try:
        r = requests.get(f"{API}/getChatMember",
            params={"chat_id": CHANNEL, "user_id": user}, timeout=10).json()
        return r.get("result", {}).get("status") in ("creator", "administrator", "member")
    except Exception:
        return False

def ask_sub(chat):
    d = {"chat_id": chat,
         "text": "Botdan foydalanish uchun avval kanalimizga obuna bo‘ling 👇",
         "reply_markup": {"inline_keyboard": [
             [{"text": "📢 Kanalga obuna bo‘lish", "url": "https://t.me/quloqqa_yoqimli"}],
             [{"text": "✅ Obuna bo‘ldim", "callback_data": "check"}]
         ]}}
    requests.post(f"{API}/sendMessage", json=d)

def reel_code(url):
    def find(s):
        s = urllib.parse.unquote(url if s is None else s)
        m = re.search(r"/(?:reel|reels|p)/([A-Za-z0-9_-]+)", s)
        return m.group(1) if m else None
    code = find(url)
    if code:
        return code
    try:
        r = requests.get(url, headers=UA, timeout=15)
        return find(r.url)
    except Exception:
        return None

def insta_direct(code):
    try:
        r = requests.get("https://api.interapi.dev/api/v1/instagram",
            params={"url": f"{IG}/reel/{code}/",
                    "api": os.environ.get("INTERAPI_KEY", "")}, timeout=30)
        print("API JAVOB:", r.status_code, r.text[:300], flush=True)
        d = r.json()
        if d.get("video_hd_url"):
            return d["video_hd_url"]
        if d.get("video_url"):
            return d["video_url"]
        for m in d.get("media", []):
            if m.get("type") == "video":
                return m.get("download_url") or m.get("url")
    except Exception as e:
        print("API XATO:", e, flush=True)
    try:
        r = requests.get(f"{KK}/reel/{code}/", headers=UA, timeout=15)
        if "video" in r.headers.get("Content-Type", ""):
            return r.url
    except Exception as e:
        print("KK XATO:", e, flush=True)
    return None

def save_file(url, path):
    with requests.get(url, headers=UA, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)

def download(chat, url, mp3):
    send(chat, "⏳ Yuklanmoqda, kuting...")
    for f in glob.glob("/tmp/media.*"):
        os.remove(f)
    try:
        code = reel_code(url) if "instagram" in url else None
        direct = insta_direct(code) if code else None
        if direct:
            save_file(direct, "/tmp/media.mp4")
        else:
            target = f"{IG}/reel/{code}/" if code else url
            opts = {
                "outtmpl": "/tmp/media.%(ext)s",
                "quiet": True, "no_warnings": True,
                "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
                "http_headers": UA,
                "format": "bestaudio/best" if mp3 else "best[ext=mp4]/best",
            }
            if mp3:
                opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                           "preferredcodec": "mp3"}]
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([target])
        if mp3 and os.path.exists("/tmp/media.mp4"):
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y",
                            "-i", "/tmp/media.mp4", "/tmp/media.mp3"],
                           capture_output=True)
            os.remove("/tmp/media.mp4")
        files = glob.glob("/tmp/media.*")
        if not files:
            raise Exception("Fayl topilmadi")
        path = files[0]
        if os.path.getsize(path) > 49 * 1024 * 1024:
            send(chat, "❌ Video juda katta (50 MB dan oshiq).")
            return
        method = "sendAudio" if mp3 else "sendVideo"
        field = "audio" if mp3 else "video"
        with open(path, "rb") as f:
            requests.post(f"{API}/{method}", data={"chat_id": chat},
                          files={field: f}, timeout=120)
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "❌ Yuklab bo‘lmadi. Boshqa havola yuborib ko‘ring.")

@app.route("/", methods=["GET"])
def home():
    return "Bot ishlayapti"

@app.route("/webhook", methods=["POST"])
def webhook():
    u = request.get_json(force=True)
    if "message" in u:
        m = u["message"]
        chat = m["chat"]["id"]
        text = m.get("text", "")
        if not subscribed(m["from"]["id"]):
            ask_sub(chat)
        elif text.startswith("/start"):
            send(chat, "Assalomu alaykum! 👋\nVideo havolasini yuboring, Video yoki MP3 qilib yuklab beraman.")
        elif "http" in text:
            links[chat] = re.search(r"https?://\S+", text).group(0)
            send(chat, "Qaysi biri kerak?", buttons=True)
        else:
            send(chat, "Video havolasini yuboring 🔗")
    if "callback_query" in u:
        q = u["callback_query"]
        chat = q["message"]["chat"]["id"]
        requests.post(f"{API}/answerCallbackQuery",
                      json={"callback_query_id": q["id"]})
        if q.get("data") == "check":
            if subscribed(q["from"]["id"]):
                send(chat, "✅ Rahmat! Endi video havolasini yuboring 🔗")
            else:
                ask_sub(chat)
        elif not subscribed(q["from"]["id"]):
            ask_sub(chat)
        else:
            url = links.get(chat)
            if url:
                threading.Thread(target=download,
                    args=(chat, url, q.get("data") == "mp3")).start()
            else:
                send(chat, "Avval havola yuboring 🔗")
    return "ok"

if __name__ == "__main__":
    base = os.environ.get("RENDER_EXTERNAL_URL")
    if base:
        requests.get(f"{API}/setWebhook", params={"url": base + "/webhook"})
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

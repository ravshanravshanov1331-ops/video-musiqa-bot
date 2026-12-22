import os, re, threading, urllib.parse, glob, subprocess
import requests
from flask import Flask, request
import yt_dlp, imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
app = Flask(__name__)
links = {}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}

def send(chat, text, buttons=None):
    d = {"chat_id": chat, "text": text}
    if buttons:
        d["reply_markup"] = {"inline_keyboard": [[
            {"text": "🎬 Video", "callback_data": "video"},
            {"text": "🎵 MP3 musiqa", "callback_data": "mp3"}
        ]]}
    requests.post(f"{API}/sendMessage", json=d, timeout=30)

def reel_code(url):
    def find(s):
        s = urllib.parse.unquote(urllib.parse.unquote(s))
        m = re.search(r"【entity-instagram¦canonical_name=Instagram】\.com/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", s)
        return m.group(1) if m else None
    code = find(url)
    if code:
        return code
    try:
        r = requests.get(url, headers=UA, timeout=20)
        return find(r.url)
    except Exception:
        return None

def insta_direct(code):
    # 1-usul: embed sahifadan video havolasini qidirish
    try:
        r = requests.get(f"https://www.instagram.com/reel/{code}/embed/",
                         headers=UA, timeout=20)
        html = r.text.replace("\\u0026", "&").replace("\\/", "/")
        m = re.search(r'"video_url":"([^"]+)"', html)
        if m:
            return m.group(1)
        m = re.search(r'https://[^"\']+\.mp4[^"\']*', html)
        if m:
            return m.group(0)
    except Exception as e:
        print("EMBED XATO:", e, flush=True)
    # 2-usul: kkinstagram orqali
    try:
        r = requests.get(f"https://www.kkinstagram.com/reel/{code}/",
                         headers=UA, timeout=30)
        if "video" in r.headers.get("Content-Type", ""):
            return r.url
    except Exception as e:
        print("KK XATO:", e, flush=True)
    return None

def save_file(url, path):
    with requests.get(url, headers=UA, timeout=120, stream=True) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1024 * 256):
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
            target = f"https://www.instagram.com/reel/{code}/" if code else url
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
                            "-i", "/tmp/media.mp4", "-vn",
                            "/tmp/media.mp3"], check=True,
                           capture_output=True)
            os.remove("/tmp/media.mp4")
        files = glob.glob("/tmp/media.*")
        if not files:
            raise Exception("Fayl topilmadi")
        path = files[0]
        if os.path.getsize(path) > 49 * 1024 * 1024:
            send(chat, "❌ Video juda katta (50 MB dan oshdi).")
            return
        method = "sendAudio" if mp3 else "sendVideo"
        field = "audio" if mp3 else "video"
        with open(path, "rb") as f:
            requests.post(f"{API}/{method}", data={"chat_id": chat},
                          files={field: f}, timeout=300)
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "❌ Yuklab bo'lmadi. Boshqa havola yuborib ko'ring.")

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
        if text.startswith("/start"):
            send(chat, "Assalomu alaykum! 👋\nVideo havolasini yuboring (Instagram, YouTube, TikTok), men video yoki MP3 qilib beraman.")
        elif "http" in text:
            links[chat] = re.search(r"https?://\S+", text).group(0)
            send(chat, "Qaysi biri kerak?", buttons=True)
        else:
            send(chat, "Video havolasini yuboring 🔗")
    if "callback_query" in u:
        q = u["callback_query"]
        chat = q["message"]["chat"]["id"]
        requests.post(f"{API}/answerCallbackQuery",
                      json={"callback_query_id": q["id"]}, timeout=30)
        url = links.get(chat)
        if url:
            threading.Thread(target=download,
                             args=(chat, url, q["data"] == "mp3")).start()
        else:
            send(chat, "Avval havola yuboring 🔗")
    return "ok"

if __name__ == "__main__":
    base = os.environ.get("RENDER_EXTERNAL_URL", "")
    if base:
        requests.get(f"{API}/setWebhook",
                     params={"url": base + "/webhook"}, timeout=30)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

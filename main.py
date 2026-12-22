import os, re, threading, urllib.parse, glob
import requests
from flask import Flask, request
import yt_dlp, imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
app = Flask(__name__)
links = {}

def send(chat, text, buttons=None):
    d = {"chat_id": chat, "text": text}
    if buttons:
        d["reply_markup"] = {"inline_keyboard": [[
            {"text": "🎬 Video", "callback_data": "video"},
            {"text": "🎵 MP3 musiqa", "callback_data": "mp3"}
        ]]}
    requests.post(f"{API}/sendMessage", json=d, timeout=30)

def fix_url(url):
    # Havola ichidan reel/p kodini topamiz (login sahifasiga o'tib ketsa ham)
    def find_code(s):
        s = urllib.parse.unquote(s)
        s = urllib.parse.unquote(s)
        m = re.search(r"instagram\.com/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", s)
        return m.group(1) if m else None
    code = find_code(url)
    if code:
        return f"https://www.instagram.com/reel/{code}/"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20, allow_redirects=True)
        code = find_code(r.url)
        if code:
            return f"https://www.instagram.com/reel/{code}/"
        return r.url
    except Exception:
        return url

def download(chat, url, mp3):
    send(chat, "⏳ Yuklanmoqda, kuting...")
    for f in glob.glob("/tmp/media.*"):
        os.remove(f)
    opts = {
        "outtmpl": "/tmp/media.%(ext)s",
        "quiet": True, "no_warnings": True,
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "http_headers": {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    }
    if mp3:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]
    else:
        opts["format"] = "best[ext=mp4]/best"
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([fix_url(url)])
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
        requests.get(f"{API}/setWebhook", params={"url": base + "/webhook"}, timeout=30)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

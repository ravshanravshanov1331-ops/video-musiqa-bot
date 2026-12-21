import os, re, threading, tempfile, hashlib
from flask import Flask, request
import requests
import yt_dlp
import imageio_ffmpeg

app = Flask(__name__)
TOKEN = os.environ.get("BOT_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"
LINKS = {}

def send(chat, text, buttons=None):
    data = {"chat_id": chat, "text": text}
    if buttons:
        data["reply_markup"] = {"inline_keyboard": buttons}
    requests.post(f"{API}/sendMessage", json=data, timeout=30)

def download(url, audio=False):
    folder = tempfile.mkdtemp()
    opts = {
        "outtmpl": os.path.join(folder, "%(title).60s.%(ext)s"),
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "noplaylist": True,
        "quiet": True,
    }
    if audio:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        opts["format"] = "best[ext=mp4][height<=720]/best[height<=720]/best"
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        path = y.prepare_filename(info)
    if audio:
        path = os.path.splitext(path)[0] + ".mp3"
    return path

def work(chat, url, audio):
    try:
        send(chat, "⏳ Yuklanmoqda, biroz kuting...")
        path = download(url, audio)
        if os.path.getsize(path) > 49 * 1024 * 1024:
            send(chat, "❌ Fayl juda katta chiqdi, 50 MB dan oshdi.")
            return
        method = "sendAudio" if audio else "sendVideo"
        field = "audio" if audio else "video"
        with open(path, "rb") as f:
            requests.post(f"{API}/{method}", data={"chat_id": chat},
                          files={field: f}, timeout=300)
    except Exception:
        send(chat, "❌ Yuklab bo'lmadi. Havola to'g'riligini tekshirib, qayta yuboring.")

@app.route("/", methods=["GET"])
def home():
    return "Bot ishlayapti"

@app.route(f"/webhook/{TOKEN}", methods=["POST"])
def webhook():
    update = request.get_json(force=True)
    if "message" in update:
        msg = update["message"]
        chat = msg["chat"]["id"]
        text = msg.get("text", "")
        urls = re.findall(r"https?://\S+", text)
        if text.startswith("/start"):
            send(chat, "Assalomu alaykum! 👋\n\nVideo havolasini yuboring, men sizga videoni va musiqasini MP3 qilib alohida beraman. 🎬🎵")
        elif urls:
            key = hashlib.md5(urls[0].encode()).hexdigest()[:12]
            LINKS[key] = urls[0]
            send(chat, "Nima yuklay?", [[
                {"text": "🎬 Video", "callback_data": f"v:{key}"},
                {"text": "🎵 MP3 musiqa", "callback_data": f"a:{key}"},
            ]])
        else:
            send(chat, "Video havolasini yuboring 🔗")
    if "callback_query" in update:
        cq = update["callback_query"]
        chat = cq["message"]["chat"]["id"]
        kind, key = cq["data"].split(":", 1)
        url = LINKS.get(key)
        requests.post(f"{API}/answerCallbackQuery",
                      json={"callback_query_id": cq["id"]}, timeout=30)
        if url:
            threading.Thread(target=work, args=(chat, url, kind == "a")).start()
        else:
            send(chat, "Havola eskiribdi, qayta yuboring 🔗")
    return "ok"

url = os.environ.get("RENDER_EXTERNAL_URL")
if url and TOKEN:
    requests.get(f"{API}/setWebhook", params={"url": f"{url}/webhook/{TOKEN}"}, timeout=30)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

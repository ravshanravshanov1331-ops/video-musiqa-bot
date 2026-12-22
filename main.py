import os, re, threading, urllib.parse, requests
from flask import Flask, request
import yt_dlp, imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
app = Flask(__name__)
links = {}

def send(chat, text, buttons=None):
    d = {"chat_id": chat, "text": text}
    if buttons: d["reply_markup"] = {"inline_keyboard": buttons}
    requests.post(f"{API}/sendMessage", json=d)

def fix_url(url):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        final = urllib.parse.unquote(r.url)
        m = re.search(r"【entity-instagram¦canonical_name=Instagram】\.com/(?:reel|p)/([A-Za-z0-9_-]+)", final)
        if m: return f"https://www.instagram.com/reel/{m.group(1)}/"
        return r.url
    except Exception:
        return url

def download(chat, url, mp3):
    send(chat, "⏳ Yuklanmoqda, kuting...")
    url = fix_url(url)
    opts = {"outtmpl": "/tmp/%(id)s.%(ext)s", "quiet": True,
            "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
            "extractor_args": {"youtube": {"player_client": ["android_vr", "web"]}}}
    if mp3:
        opts.update(format="bestaudio/best", postprocessors=[{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}])
    else:
        opts.update(format="best[ext=mp4]/best")
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=True)
            path = y.prepare_filename(info)
        if mp3: path = os.path.splitext(path)[0] + ".mp3"
        method = "sendAudio" if mp3 else "sendVideo"
        key = "audio" if mp3 else "video"
        with open(path, "rb") as f:
            requests.post(f"{API}/{method}", data={"chat_id": chat}, files={key: f})
        os.remove(path)
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "❌ Yuklab bo'lmadi. Boshqa havola yuborib ko'ring.")

@app.route("/webhook", methods=["POST"])
def webhook():
    u = request.get_json(force=True)
    if "message" in u:
        chat = u["message"]["chat"]["id"]
        text = u["message"].get("text", "")
        if text.startswith("/start"):
            send(chat, "Salom! 👋 Video havolasini yuboring, men video yoki musiqasini (MP3) yuklab beraman.")
        elif "http" in text:
            links[chat] = re.search(r"https?://\S+", text).group(0)
            send(chat, "Qaysi biri kerak?", [[{"text": "🎬 Video", "callback_data": "video"},
                                              {"text": "🎵 MP3 musiqa", "callback_data": "mp3"}]])
        else:
            send(chat, "Video havolasini yuboring 🔗")
    if "callback_query" in u:
        cq = u["callback_query"]
        chat = cq["message"]["chat"]["id"]
        requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": cq["id"]})
        if chat in links:
            threading.Thread(target=download, args=(chat, links[chat], cq["data"] == "mp3")).start()
    return "ok"

@app.route("/")
def home(): return "Bot ishlayapti"

if __name__ == "__main__":
    ext = os.environ.get("RENDER_EXTERNAL_URL")
    if ext: requests.get(f"{API}/setWebhook", params={"url": ext + "/webhook"})
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

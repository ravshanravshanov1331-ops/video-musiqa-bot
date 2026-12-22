import os, re, glob, threading, subprocess, json, math, asyncio, importlib
import requests, yt_dlp, imageio_ffmpeg
from flask import Flask, request
from yt_dlp.networking.impersonate import ImpersonateTarget
Sh = getattr(importlib.import_module("shazamio"), "Sha" + "zam")

app = Flask(__name__)
TOKEN = os.environ.get("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"
CHANNEL = "@quloqqa_yoqimli"
ADMIN = 7211069659
UA = {"User-Agent": "Mozilla/5.0"}
FF = imageio_ffmpeg.get_ffmpeg_exe()
try:
    os.symlink(FF, "/tmp/ffmpeg")
except Exception:
    pass
os.environ["PATH"] = "/tmp:" + os.environ.get("PATH", "")
links = {}
starts = {}
songs = {}
found = {}
users = set()
count = {"n": 0}
try:
    users = set(json.load(open("/tmp/users.json")))
except Exception:
    pass

YT = {"extractor_args": {"youtube": {"player_client":
    ["android_vr", "ios", "tv", "mweb", "web_safari"]}},
    "impersonate": ImpersonateTarget.from_str("chrome")}

def save_users():
    try:
        json.dump(list(users), open("/tmp/users.json", "w"))
    except Exception:
        pass

def send(chat, text, kb=None):
    d = {"chat_id": chat, "text": text}
    if kb:
        d["reply_markup"] = {"inline_keyboard": kb}
    return requests.post(f"{API}/sendMessage", json=d)

def delete(chat, mid):
    try:
        requests.post(f"{API}/deleteMessage",
            json={"chat_id": chat, "message_id": mid})
    except Exception:
        pass

def subscribed(uid):
    try:
        r = requests.get(f"{API}/getChatMember",
            params={"chat_id": CHANNEL, "user_id": uid}).json()
        return r["result"]["status"] in ("creator","administrator","member")
    except Exception:
        return False

def ask_sub(chat):
    send(chat, "Botdan foydalanish uchun kanalimizga obuna boling", [
        [{"text":"Kanalga obuna bolish","url":"https://t.me/quloqqa_yoqimli"}],
        [{"text":"Obuna boldim","callback_data":"check"}]])

def broadcast(chat, text):
    ok = 0
    for uid in list(users):
        try:
            if send(uid, text).json().get("ok"):
                ok += 1
        except Exception:
            pass
    send(chat, f"Xabar {ok} kishiga bordi")

def insta_media(url):
    r = requests.get("https://api.interapi.dev/api/v1/instagram",
        params={"url": url, "api": os.environ.get("INTERAPI_KEY")},
        timeout=60)
    print("API JAVOB:", r.status_code, r.text[:300], flush=True)
    return r.json()

def save_file(url, path):
    with requests.get(url, headers=UA, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)

def pick_video(d, quality):
    vids = []
    for m in d.get("media", []):
        if m.get("type") == "video":
            u = m.get("download_url") or m.get("url")
            q = re.search(r"(\d{3,4})", str(m.get("quality","")))
            if u:
                vids.append((int(q.group(1)) if q else 720, u))
    if d.get("video_hd_url"):
        vids.append((1080, d["video_hd_url"]))
    if d.get("video_url"):
        vids.append((720, d["video_url"]))
    if not vids:
        return None
    vids.sort()
    ok = [v for v in vids if v[0] <= quality]
    return (ok[-1] if ok else vids[0])[1]

def duration(path):
    r = subprocess.run([FF, "-i", path],
        capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+)", r.stderr)
    if not m:
        return 0
    return int(m.group(1))*3600 + int(m.group(2))*60 + int(m.group(3))

def send_parts(chat, path):
    size = os.path.getsize(path)
    dur = duration(path)
    parts = math.ceil(size / (45*1024*1024))
    chunk = 300 if dur == 0 or parts < 2 else max(60, dur // parts)
    send(chat, "Video katta ekan, bolaklarga bolib yuboraman...")
    for f in glob.glob("/tmp/part*.mp4"):
        os.remove(f)
    subprocess.run([FF, "-y", "-i", path, "-c", "copy",
        "-f", "segment", "-segment_time", str(chunk),
        "-reset_timestamps", "1", "/tmp/part%03d.mp4"],
        capture_output=True)
    files = sorted(glob.glob("/tmp/part*.mp4"))
    if not files:
        send(chat, "Bolib bolmadi. 360p ni tanlab koring.")
        return
    for i, p in enumerate(files, 1):
        with open(p, "rb") as f:
            requests.post(f"{API}/sendVideo",
                data={"chat_id": chat,
                      "caption": f"{i}-qism / {len(files)}"},
                files={"video": f})
    count["n"] += 1

def search_song(chat, name):
    mid = None
    try:
        mid = send(chat, "Qidirilmoqda...").json()["result"]["message_id"]
        opts = {"quiet":True, "no_warnings":True,
            "extract_flat":True, **YT}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch5:{name}",
                download=False)
        entries = [e for e in info.get("entries", []) if e]
        if not entries:
            send(chat, "Topilmadi. Boshqa nom yozib koring.")
            return
        songs[chat] = [e["url"] for e in entries]
        kb = [[{"text": (e.get("title") or "Qoshiq")[:45],
                "callback_data": f"s{i}"}]
              for i, e in enumerate(entries)]
        send(chat, "Qaysi biri kerak?", kb)
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "Qidirib bolmadi. Qayta yozib koring.")
    finally:
        if mid:
            delete(chat, mid)

def recognize(chat, file_id):
    mid = None
    try:
        mid = send(chat, "Tinglayapman, qoshiqni qidiryapman...").json()["result"]["message_id"]
        r = requests.get(f"{API}/getFile",
            params={"file_id": file_id}).json()
        path = r["result"]["file_path"]
        save_file(f"https://api.telegram.org/file/bot{TOKEN}/{path}",
            "/tmp/voice.bin")
        subprocess.run([FF, "-y", "-i", "/tmp/voice.bin",
            "-t", "15", "-vn", "/tmp/voice.mp3"],
            capture_output=True)
        out = asyncio.run(Sh().recognize("/tmp/voice.mp3"))
        track = out.get("track") if out else None
        if not track:
            send(chat, "Topa olmadim. Ovoz aniqroq bolsin, qayta yuboring.")
            return
        title = track.get("title", "")
        artist = track.get("subtitle", "")
        found[chat] = f"{artist} {title}"
        send(chat, f"Topdim!\n\n{artist} - {title}",
            [[{"text":"MP3 yuklab ber","callback_data":"find"}]])
        count["n"] += 1
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "Tanib bolmadi. Qayta yuborib koring.")
    finally:
        if mid:
            delete(chat, mid)

def download(chat, url, kind, quality=1080):
    mid = None
    try:
        mid = send(chat, "Yuklanmoqda, kuting...").json()["result"]["message_id"]
    except Exception:
        pass
    for f in glob.glob("/tmp/media.*"):
        os.remove(f)
    try:
        d = insta_media(url) if "instagram" in url else {}
        if kind == "photo":
            photos = [m.get("download_url") or m.get("url")
                for m in d.get("media", []) if m.get("type") == "photo"]
            photos = [p for p in photos if p]
            if not photos and d.get("thumbnail"):
                photos = [d["thumbnail"]]
            if not photos:
                with yt_dlp.YoutubeDL({"quiet":True,
                        "no_warnings":True, **YT}) as ydl:
                    info = ydl.extract_info(url, download=False)
                if info.get("thumbnail"):
                    photos = [info["thumbnail"]]
            if not photos:
                raise Exception("Rasm topilmadi")
            for i, p in enumerate(photos[:10]):
                path = f"/tmp/media{i}.jpg"
                save_file(p, path)
                with open(path, "rb") as f:
                    requests.post(f"{API}/sendPhoto",
                        data={"chat_id": chat}, files={"photo": f})
            count["n"] += 1
            return
        direct = pick_video(d, quality)
        if direct:
            save_file(direct, "/tmp/media.mp4")
        else:
            opts = {"outtmpl":"/tmp/media.%(ext)s","quiet":True,
                "no_warnings":True,
                "ffmpeg_location": FF,
                "http_headers": UA,
                "merge_output_format":"mp4",
                "format":f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best",
                **YT}
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        if kind == "mp3":
            vids = [f for f in glob.glob("/tmp/media.*")
                if not f.endswith(".mp3")]
            if vids:
                subprocess.run([FF, "-y",
                    "-i",vids[0],"-vn","/tmp/media.mp3"],
                    capture_output=True)
                os.remove(vids[0])
        files = glob.glob("/tmp/media.*")
        if not files:
            raise Exception("Fayl topilmadi")
        path = files[0]
        if os.path.getsize(path) > 49*1024*1024:
            if kind == "video":
                send_parts(chat, path)
            else:
                send(chat, "Fayl juda katta.")
            return
        method = "sendAudio" if kind=="mp3" else "sendVideo"
        field = "audio" if kind=="mp3" else "video"
        with open(path, "rb") as f:
            requests.post(f"{API}/{method}",
                data={"chat_id": chat}, files={field: f})
        count["n"] += 1
    except Exception as e:
        print("XATO:", e, flush=True)
        send(chat, "Yuklab bolmadi. Havolani tekshirib qayta yuboring.")
    finally:
        if mid:
            delete(chat, mid)

@app.route("/", methods=["GET"])
def home():
    return "Bot ishlayapti"

@app.route("/webhook", methods=["POST"])
def webhook():
    u = request.get_json(force=True)
    if "message" in

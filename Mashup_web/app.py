import os
import re
import sys
import zipfile
import smtplib
from datetime import datetime
from email.message import EmailMessage

from flask import Flask, render_template, request
import yt_dlp
from pydub import AudioSegment

app = Flask(__name__)


SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "tanishkarathee2705@gmail.com"
SENDER_APP_PASSWORD = "Tanishka#123"

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
WORK_DIR = os.path.join(BASE_DIR, "work")

def is_valid_email(email: str) -> bool:
    # Simple strong-enough email pattern for assignment validation
    return bool(re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", email))

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def clean_folder(path: str):
    if os.path.exists(path):
        for root, dirs, files in os.walk(path):
            for f in files:
                try:
                    os.remove(os.path.join(root, f))
                except:
                    pass

def download_audios(singer: str, n: int, out_dir: str):
    """
    Downloads N results from YouTube search and extracts MP3 into out_dir.
    """
    ensure_dir(out_dir)

    # yt-dlp options: extract best audio and convert to mp3
    ydl_opts = {
    "format": "bestaudio[ext=m4a]/bestaudio/best",
    "outtmpl": os.path.join(out_dir, "%(title).80s.%(ext)s"),
    "quiet": True,
    "noplaylist": True,
    "retries": 5,
    "fragment_retries": 5,
    "socket_timeout": 30,
    "postprocessors": [{
        "key": "FFmpegExtractAudio",
        "preferredcodec": "mp3",
    }],
}


    search_query = f"ytsearch{n}:{singer} songs"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([search_query])

def trim_and_merge(mp3_dir: str, duration_sec: int, output_mp3: str):
    merged = AudioSegment.empty()
    count = 0

    for fname in os.listdir(mp3_dir):
        if fname.lower().endswith(".mp3"):
            path = os.path.join(mp3_dir, fname)
            audio = AudioSegment.from_mp3(path)
            merged += audio[: duration_sec * 1000]
            count += 1

    if count == 0:
        raise RuntimeError("No MP3 files found after download. Check yt-dlp/ffmpeg setup.")

    merged.export(output_mp3, format="mp3")

def make_zip(files: list[str], zip_path: str):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, arcname=os.path.basename(f))

def send_email_with_zip(receiver: str, zip_path: str):
    msg = EmailMessage()
    msg["Subject"] = "Your Mashup Result (ZIP)"
    msg["From"] = SENDER_EMAIL
    msg["To"] = receiver
    msg.set_content("Hello,\n\nAttached is your mashup output in ZIP format.\n\nThanks.")

    with open(zip_path, "rb") as f:
        data = f.read()

    msg.add_attachment(data, maintype="application", subtype="zip", filename=os.path.basename(zip_path))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
        server.send_message(msg)

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/submit")
def submit():
    singer = (request.form.get("singer") or "").strip()
    n_str = (request.form.get("n") or "").strip()
    dur_str = (request.form.get("duration") or "").strip()
    email = (request.form.get("email") or "").strip()

    # Validate inputs
    if not singer:
        return render_template("index.html", message="Singer name is required.", success=False)

    if not n_str.isdigit() or not dur_str.isdigit():
        return render_template("index.html", message="Number of videos and duration must be integers.", success=False)

    n = int(n_str)
    duration = int(dur_str)

    if n <= 10:
        return render_template("index.html", message="Number of videos must be greater than 10.", success=False)

    if duration <= 20:
        return render_template("index.html", message="Duration must be greater than 20 seconds.", success=False)

    if not is_valid_email(email):
        return render_template("index.html", message="Email ID is not valid. Please enter a correct email.", success=False)

    # Work folders
    ensure_dir(WORK_DIR)
    job_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_dir = os.path.join(WORK_DIR, job_id)
    downloads_dir = os.path.join(job_dir, "downloads")
    ensure_dir(downloads_dir)

    output_mp3 = os.path.join(job_dir, "mashup.mp3")
    output_zip = os.path.join(job_dir, "result.zip")

    try:
        # 1) Download
        download_audios(singer, n, downloads_dir)

        # 2) Trim + merge
        trim_and_merge(downloads_dir, duration, output_mp3)

        # 3) Zip
        make_zip([output_mp3], output_zip)

        # 4) Email ZIP
        send_email_with_zip(email, output_zip)

        return render_template(
            "index.html",
            message="✅ Mashup created and sent to your email as a ZIP file!",
            success=True
        )

    except Exception as e:
        return render_template("index.html", message=f"❌ Error: {str(e)}", success=False)

if __name__ == "__main__":
    # Run: python app.py
    app.run(debug=True)

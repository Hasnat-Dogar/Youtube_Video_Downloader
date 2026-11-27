import os
import re
import json
import time
import uuid
import queue
import tempfile
import threading
import requests
import yt_dlp
import imageio_ffmpeg
from urllib.parse import urlparse
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, jsonify, Response, send_file, after_this_request

app = Flask(__name__)

# Cross-platform temporary storage (works on Windows, Mac, Linux, Cloud)
TEMP_FOLDER = os.path.join(tempfile.gettempdir(), "ydownloader_jobs")
os.makedirs(TEMP_FOLDER, exist_ok=True)
FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()

# Store active download jobs in memory
JOBS = {}

YT_PATTERN = r"^https?://(www\.|m\.)?(youtube\.com/(watch\?v=|shorts/|embed/)|youtu\.be/)[\w\-]{11}.*$"
SPOTIFY_PATTERN = r"^https?://open\.spotify\.com/(intl-[a-z]{2}/)?track/[a-zA-Z0-9]{22}.*$"

def is_safe_url(raw_url):
    """Prevents SSRF attacks by ensuring URLs only point to valid YouTube or Spotify domains."""
    try:
        parsed = urlparse(raw_url)
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").lower()
        
        # Define allowed base domains (handling subdomains like open.spotify.com or www.youtube.com)
        allowed_domains = ("youtube.com", "youtu.be", "spotify.com")
        
        return any(host == domain or host.endswith("." + domain) for domain in allowed_domains)
    except Exception:
        return False

def resolve_target(raw_url, platform):
    """Validates platform match and resolves Spotify track metadata into a YouTube audio search."""
    if not is_safe_url(raw_url):
        raise ValueError("Security Alert: Only official YouTube or Spotify track links are allowed.")

    if platform == "spotify":
        if not re.match(SPOTIFY_PATTERN, raw_url):
            raise ValueError("Please enter a valid Spotify track link (e.g., https://open.spotify.com/track/...).")
        
        # Use a realistic browser User-Agent so Spotify doesn't block the request
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
        resp = requests.get(raw_url, headers=headers, timeout=10)
        resp.raise_for_status()
        
        # Spotify stores the track name and artist in the Open Graph title meta tag (<meta property="og:title" content="...">)
        match = re.search(r'<meta\s+property=["\']og:title["\']\s+content=["\'](.*?)["\']', resp.text, re.IGNORECASE)
        
        if not match:
            # Fallback to standard <title> tag if og:title isn't found
            match = re.search(r"<title>(.*?)</title>", resp.text, re.IGNORECASE)
            
        if not match:
            raise ValueError("Unable to read track details from Spotify. The link might be invalid or restricted.")
            
        clean_title = match.group(1).replace(" | Spotify", "").strip()
        
        # yt-dlp search query syntax to find the exact track on YouTube audio
        return f"ytsearch1:{clean_title} official audio", clean_title
        
    elif platform == "youtube":
        if not re.match(YT_PATTERN, raw_url):
            raise ValueError("Please enter a valid YouTube video or Shorts URL.")
        return raw_url, None

    else:
        raise ValueError("Invalid platform selected.")


def build_ydl_opts(fmt, resolution, out_tmpl=None, hook=None):
    opts = {
        "noplaylist": True,
        "ffmpeg_location": FFMPEG_PATH,
        "retries": 5,
        "fragment_retries": 5,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 15,
    }
    if out_tmpl:
        opts["outtmpl"] = out_tmpl
    if hook:
        opts["progress_hooks"] = [hook]

    if fmt == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }
        ]
    else:
        if resolution and resolution != "auto":
            opts["format"] = f"bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]/best"
        else:
            opts["format"] = "bestvideo+bestaudio/best"
        opts["merge_output_format"] = "mp4"

    return opts


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/info", methods=["POST"])
def get_info():
    data = request.get_json(silent=True) or {}
    raw_url = data.get("url", "").strip()
    platform = data.get("platform", "youtube").strip().lower()
    fmt = "mp3" if platform == "spotify" else data.get("format", "mp4").strip().lower()
    resolution = data.get("resolution", "1080").strip().lower()

    if fmt not in ("mp3", "mp4"):
        return jsonify({"success": False, "error": "Invalid format selected."}), 400

    try:
        target_url, spotify_title = resolve_target(raw_url, platform)
        opts = build_ydl_opts(fmt, resolution)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target_url, download=False)
            if "entries" in info:
                if not info["entries"]:
                    raise ValueError("No matching audio stream found for this track.")
                info = info["entries"]

            total_bytes = 0
            if "requested_formats" in info:
                for f in info["requested_formats"]:
                    total_bytes += f.get("filesize") or f.get("filesize_approx") or 0
            else:
                total_bytes = info.get("filesize") or info.get("filesize_approx") or 0

            size_mb = round(total_bytes / (1024 * 1024), 2)

            return jsonify({
                "success": True,
                "title": spotify_title or info.get("title", "Unknown Title"),
                "thumbnail": info.get("thumbnail", ""),
                "duration": info.get("duration_string", "Live / N/A"),
                "size_mb": size_mb,
                "format": fmt.upper()
            })

    except yt_dlp.utils.DownloadError:
        return jsonify({"success": False, "error": "Media unavailable, private, or region-restricted."}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


def run_download_worker(job_id, target_url, fmt, resolution, custom_title):
    q = JOBS[job_id]["queue"]

    def progress_hook(d):
        if d["status"] == "downloading":
            raw_pct = d.get("_percent_str", "0%").strip()
            # Strip ANSI color codes if present
            clean_pct = re.sub(r"\x1b\[[0-9;]*m", "", raw_pct).replace("%", "").strip()
            try:
                pct_num = min(99, max(0, float(clean_pct)))
            except ValueError:
                pct_num = 0
            speed = re.sub(r"\x1b\[[0-9;]*m", "", d.get("_speed_str", "N/A")).strip()
            q.put({"status": "downloading", "percent": pct_num, "speed": speed})
        elif d["status"] == "finished":
            q.put({"status": "processing", "percent": 99, "speed": "Merging audio/video..."})

    try:
        out_tmpl = os.path.join(TEMP_FOLDER, f"{job_id}_%(title)s.%(ext)s")
        opts = build_ydl_opts(fmt, resolution, out_tmpl=out_tmpl, hook=progress_hook)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target_url, download=True)
            if "entries" in info:
                info = info["entries"]

            raw_path = ydl.prepare_filename(info)
            base, _ = os.path.splitext(raw_path)
            final_path = f"{base}.{fmt}"

            if not os.path.exists(final_path):
                raise FileNotFoundError("Processed file could not be located on server.")

            title = custom_title or info.get("title", "download")
            safe_name = f"{secure_filename(title) or 'media'}.{fmt}"

            JOBS[job_id]["file_path"] = final_path
            JOBS[job_id]["download_name"] = safe_name
            q.put({"status": "done", "percent": 100, "speed": "Ready!"})

    except Exception as e:
        q.put({"status": "error", "message": str(e)})


@app.route("/api/start-download", methods=["POST"])
def start_download():
    data = request.get_json(silent=True) or {}
    raw_url = data.get("url", "").strip()
    platform = data.get("platform", "youtube").strip().lower()
    fmt = "mp3" if platform == "spotify" else data.get("format", "mp4").strip().lower()
    resolution = data.get("resolution", "1080").strip().lower()

    try:
        target_url, spotify_title = resolve_target(raw_url, platform)
        job_id = uuid.uuid4().hex
        JOBS[job_id] = {
            "queue": queue.Queue(),
            "file_path": None,
            "download_name": None,
            "created": time.time()
        }

        thread = threading.Thread(
            target=run_download_worker,
            args=(job_id, target_url, fmt, resolution, spotify_title),
            daemon=True
        )
        thread.start()

        return jsonify({"success": True, "job_id": job_id})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/progress/<job_id>")
def stream_progress(job_id):
    if not re.match(r"^[a-f0-9]{32}$", job_id) or job_id not in JOBS:
        return Response("data: {\"status\":\"error\",\"message\":\"Invalid job ID\"}\n\n", mimetype="text/event-stream")

    def event_stream():
        q = JOBS[job_id]["queue"]
        while True:
            try:
                msg = q.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"
                if msg["status"] in ("done", "error"):
                    break
            except queue.Empty:
                yield "data: {\"status\":\"ping\"}\n\n"

    return Response(event_stream(), mimetype="text/event-stream")


@app.route("/api/fetch/<job_id>")
def fetch_file(job_id):
    if not re.match(r"^[a-f0-9]{32}$", job_id) or job_id not in JOBS:
        return "Invalid or expired download link.", 404

    job = JOBS[job_id]
    file_path = job.get("file_path")
    download_name = job.get("download_name", "download.mp4")

    if not file_path or not os.path.exists(file_path):
        return "File not ready or already removed.", 404

    @after_this_request
    def cleanup(response):
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
            JOBS.pop(job_id, None)
        except Exception:
            pass
        return response

    return send_file(file_path, as_attachment=True, download_name=download_name)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)

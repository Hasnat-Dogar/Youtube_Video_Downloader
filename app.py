import os
import re
import tempfile
from flask import Flask, request, render_template_string, send_file, after_this_request
import yt_dlp
import imageio_ffmpeg

app = Flask(__name__)

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
YT_PATTERN = r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+$"

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Media Downloader</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 500px; margin: 40px auto; padding: 20px; background: #f9fafb; }
        .card { background: white; padding: 24px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }
        h2 { margin-top: 0; }
        label { display: block; margin-top: 14px; font-weight: 600; font-size: 14px; }
        input, select, button { width: 100%; padding: 10px; margin-top: 6px; border-radius: 8px; border: 1px solid #d1d5db; box-sizing: border-box; }
        button { background: #2563eb; color: white; font-weight: 600; border: none; margin-top: 20px; cursor: pointer; }
        button:hover { background: #1d4ed8; }
        .error { color: #dc2626; margin-top: 12px; font-size: 14px; }
    </style>
</head>
<body>
    <div class="card">
        <h2>YouTube Downloader</h2>
        <form method="POST" action="/download">
            <label for="url">YouTube URL</label>
            <input type="text" id="url" name="url" placeholder="https://www.youtube.com/watch?v=..." required>

            <label for="format">Format</label>
            <select id="format" name="format" onchange="toggleRes()">
                <option value="mp4">MP4 (Video)</option>
                <option value="mp3">MP3 (Audio Only)</option>
            </select>

            <div id="res-group">
                <label for="resolution">Resolution</label>
                <select id="resolution" name="resolution">
                    <option value="best">Auto (Best Available)</option>
                    <option value="1080">1080p (Full HD)</option>
                    <option value="720">720p (HD)</option>
                    <option value="480">480p</option>
                </select>
            </div>

            <button type="submit">Download</button>
        </form>
        {% if error %}
            <p class="error">{{ error }}</p>
        {% endif %}
    </div>

    <script>
        function toggleRes() {
            const fmt = document.getElementById("format").value;
            document.getElementById("res-group").style.display = (fmt === "mp3") ? "none" : "block";
        }
    </script>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/download", methods=["POST"])
def download():
    url = request.form.get("url", "").strip()
    fmt = request.form.get("format", "mp4")
    resolution = request.form.get("resolution", "best")

    if not re.match(YT_PATTERN, url):
        return render_template_string(HTML_TEMPLATE, error="Invalid YouTube URL."), 400

    # Vercel only allows writing to /tmp
    temp_dir = tempfile.mkdtemp(dir="/tmp")

    ydl_opts = {
        "outtmpl": os.path.join(temp_dir, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ffmpeg_location": FFMPEG_PATH,
        "retries": 3,
    }

    if fmt == "mp3":
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]
    else:
        if resolution != "best":
            ydl_opts["format"] = f"bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]/best"
        else:
            ydl_opts["format"] = "bestvideo+bestaudio/best"
        ydl_opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            base, _ = os.path.splitext(filename)
            final_path = f"{base}.{fmt}"

        if not os.path.exists(final_path):
            return render_template_string(HTML_TEMPLATE, error="Could not process the requested file."), 500

        @after_this_request
        def cleanup(response):
            try:
                if os.path.exists(final_path):
                    os.remove(final_path)
                os.rmdir(temp_dir)
            except OSError:
                pass
            return response

        return send_file(final_path, as_attachment=True)

    except yt_dlp.utils.DownloadError:
        return render_template_string(HTML_TEMPLATE, error="Download failed: Video is unavailable, private, or blocked."), 400
    except Exception as e:
        return render_template_string(HTML_TEMPLATE, error=f"Server error: {str(e)}"), 500


# if __name__ == "__main__":
#     app.run(debug=True, port=5000)
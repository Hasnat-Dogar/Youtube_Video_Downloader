from flask import Flask, render_template, request, jsonify, send_file, after_this_request
import os
import re
import tempfile
import traceback
import yt_dlp
import imageio_ffmpeg

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = "Ayc3grfo87_ybndi"

YT_PATTERN = r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+$"


@app.route("/", methods=["GET"])
def index():
    try:
        return render_template("index.html")
    except Exception as e:
        files = os.listdir(BASE_DIR)
        return (
            f"<pre>Error loading template: {e}\nFiles in BASE_DIR: {files}\n\n{traceback.format_exc()}</pre>",
            500,
        )


@app.route("/download", methods=["POST"])
def download():
    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()
    fmt_choice = data.get("format", "mp4")
    res_choice = data.get("resolution", "5")

    if not re.match(YT_PATTERN, url):
        return jsonify({"success": False, "error": "Invalid YouTube URL."}), 400

    # Vercel serverless requires writing temporary files to /tmp
    temp_dir = tempfile.mkdtemp(dir="/tmp")
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

    ydl_opts = {
        "outtmpl": os.path.join(temp_dir, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ffmpeg_location": ffmpeg_path,
        "retries": 5,
        "fragment_retries": 5,
    }

    # Format & Resolution Setup
    if fmt_choice == "mp3":
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }
        ]
    else:
        res_map = {"1": "480", "2": "720", "3": "1080", "4": "2160"}
        height = res_map.get(str(res_choice))

        if height:
            ydl_opts["format"] = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
        else:
            ydl_opts["format"] = "bestvideo+bestaudio/best"

        ydl_opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            base, _ = os.path.splitext(filename)
            final_path = f"{base}.{fmt_choice}"

        if not os.path.exists(final_path):
            return jsonify({"success": False, "error": "Could not process the requested file."}), 500

        # Clean up temporary files after sending the file to the user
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
        return jsonify({"success": False, "error": "Download failed: Video may be private, unavailable, or blocked."}), 400
    except Exception as e:
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


# if __name__ == "__main__":
#     app.run(debug=True, port=5000)

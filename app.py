from flask import Flask, render_template, request, jsonify
import os
import re
import yt_dlp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=BASE_DIR,
    static_folder=BASE_DIR,
    static_url_path=""
)

YT_PATTERN = r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+$"


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/download", methods=["POST"])
def download():
    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()
    fmt_choice = data.get("format", "mp4")
    res_choice = str(data.get("resolution", "5"))

    if not re.match(YT_PATTERN, url):
        return jsonify({"success": False, "error": "Invalid YouTube URL."}), 400

    res_map = {"1": "480", "2": "720", "3": "1080", "4": "2160"}
    height = res_map.get(res_choice)

    if fmt_choice == "mp3":
        fmt_str = "bestaudio[ext=m4a]/bestaudio/best"
    elif height:
        fmt_str = f"best[height<={height}][ext=mp4]/best[ext=mp4]/best"
    else:
        fmt_str = "best[ext=mp4]/best"

    ydl_opts = {
        "format": fmt_str,
        "quiet": True,
        "noplaylist": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["ios", "android", "tv_embedded"]
            }
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            direct_url = info.get("url")
            title = re.sub(r'[\\/*?:"<>|]', "", info.get("title", "video"))
            ext = "m4a" if fmt_choice == "mp3" else info.get("ext", "mp4")

        if not direct_url:
            return jsonify({"success": False, "error": "Could not extract stream link."}), 400

        return jsonify({
            "success": True,
            "download_url": direct_url,
            "filename": f"Downloads_{title}.{ext}"
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


if __name__ == "__main__":
    app.run(debug=True, port=5000)

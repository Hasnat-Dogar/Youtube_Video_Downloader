# Modules
import os
import re
import yt_dlp
import imageio_ffmpeg
from yt_dlp.utils import DownloadError
import tempfile

# app = Flask(__name__)
# app.secret_key = 'Ayc3grfo87_ybndi'
# # app.debug = True

# Paths
# save_folder = os.path.expanduser("~/Downloads/Youtube_Videos")
temp_dir = tempfile.mkdtemp(dir="/tmp")
# os.makedirs(save_folder, exist_ok=True)
ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

# Functions
# Function for Downloading Progress Bar
def my_hook(d):
    if d['status'] == 'downloading':
        print(f"\rDownloading... {d.get('_percent_str', 'N/A')} complete (Speed: {d.get('_speed_str', 'N/A')})    ", end="", flush=True)
    elif d['status'] == 'finished':
        print("\nDownload complete, now converting/processing...")

# URL Pattern
yt_pattern = r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+$"

while True:
    # Inputs
    # i) link (url)
    while True:
        url = input("Enter YouTube URL: ").strip()
        if re.match(yt_pattern, url):
            break
        print("Invalid URL! Please enter a valid YouTube link.")

    # ii) format (mp3 or mp4)
    print("1. mp3 (Audio)")
    print("2. mp4 (Video)")
    while True:
        fmt_choice = input("Choose format ('1' or '2'): ").strip()
        if fmt_choice in ("1", "2"):
            break
        print("Invalid choice! Type 1 or 2.")

    # Python dictionary for yt-dlp
    ydl_opts = {
        # "outtmpl" : os.path.join(save_fo lder, "%(title)s.%(ext)s"),
        "outtmpl": os.path.join(temp_dir, "%(title)s.%(ext)s"),
        "noplaylist" : True,
        "ffmpeg_location" : ffmpeg_path,
        "retries": 5,
        "fragment_retries": 5,
        "progress_hooks": [my_hook],
    }

    # Input conditions to handle formats
    # i) for Audio 
    if fmt_choice == "1":
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320"
            }
        ]

    # ii) for Video
    elif fmt_choice == "2":
        print("1. 480px")
        print("2. 720px")
        print("3. 1080px")
        print("4. 4K (2160px)")
        print("5. Auto (Best) ")

        while True:
            res_choice = input("Choose Resolution (1-5): ").strip()
            if res_choice in ("1", "2", "3", "4", "5"):
                break
            print("Invalid choice! Type a single digit.")

        res_map = {
            "1": "480", 
            "2": "720", 
            "3": "1080", 
            "4": "2160"
        }
        height = res_map.get(res_choice)

        if height:
            ydl_opts["format"] = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
        else:
            ydl_opts["format"] = "bestvideo+bestaudio/best"

        ydl_opts["merge_output_format"] = "mp4"

    # Downloading Process
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            print("\nChecking video details and storage size...")
            info = ydl.extract_info(url, download=False)

            # Calculate estimated memory or storage
            total_bytes = 0
            if "requested_formats" in info:
                for f in info["requested_formats"]:
                    total_bytes += f.get("filesize") or f.get("filesize_approx") or 0
            else:
                total_bytes = info.get("filesize") or info.get("filesize_approx") or 0

            size_mb = total_bytes / (1024 * 1024)
            print(f"Title: {info.get('title', 'Unknown')}")
            print(f"Estimated Storage Needed: {size_mb:.2f} MB")

            confirm = input("Proceed with download? (y/n): ").strip().lower()
            if confirm != "y":
                print("Download skipped.")
            else:
                ydl.download([url])
                print("\nDownloaded Successfully!")

    except DownloadError:
        print("Download failed: Video may be private, unavailable, or blocked.")

    except KeyboardInterrupt:
        print("\nDownload cancelled by user.")
        break

    except Exception as e:
        print(f"Unexpected error: {e}")

    # Ask to continue or exit
    again = input("\nDo you want to download another video? (y/n): ").strip().lower()
    if again != "y":
        print("Exiting downloader. Goodbye!")
        break

# if __name__ == "__main__":
#     app.run(debug=True)

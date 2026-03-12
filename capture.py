#!/usr/bin/env python3

import os
import re
import sys
import shutil
import argparse
import subprocess
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from playwright.sync_api import sync_playwright

# --- 1. CLI ARGUMENT PARSING WITH HELP MENU ---
parser = argparse.ArgumentParser(description="Automated Google Drive Batch Video Downloader")
parser.add_argument("folder_url", help="The Google Drive folder URL enclosed in quotes.")
parser.add_argument("range", help="The video number range to process (e.g., 1-41).")
parser.add_argument("output_dir", help="The base directory where folders will be created.")
parser.add_argument("--browser", choices=["chromium", "chrome", "edge", "firefox"], default="chromium", 
                    help="The browser engine to utilize (default: chromium).")

args = parser.parse_args()

folder_url = args.folder_url
range_input = args.range
base_dir = args.output_dir
browser_choice = args.browser

try:
    start_num, end_num = map(int, range_input.split('-'))
except ValueError:
    print("Error: Range must be in format '1-41'")
    sys.exit(1)

MIN_FILE_SIZE = 5 * 1024 * 1024  # 5 MiB anomaly threshold
MAX_RETRIES = 3 

# Ensuring external dependencies are installed and accessible globally
ARIA2C_PATH = shutil.which("aria2c")
FFMPEG_PATH = shutil.which("ffmpeg")

if not ARIA2C_PATH or not FFMPEG_PATH:
    print("CRITICAL ERROR: 'aria2c' or 'ffmpeg' is missing from your system PATH.")
    sys.exit(1)

video_requests = []
audio_requests = []

def remove_range(url):
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "range" in qs:
        del qs["range"]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query))

def cut_to_ump_keyword(url):
    if "&ump=" in url:
        return url.split("&ump=")[0] + "&ump"
    if "&ump&" in url:
        return url.split("&ump")[0] + "&ump"
    return url

def clean_url(url):
    url = remove_range(url)
    url = cut_to_ump_keyword(url)
    return url

def cookies_to_header(cookies):
    allowed_domains = ["google.com", "drive.google.com", ".googlevideo.com", "googleusercontent.com"]
    cookie_parts = []
    for c in cookies:
        domain = c.get("domain", "")
        if any(d in domain for d in allowed_domains):
            cookie_parts.append(f"{c['name']}={c['value']}")
    return "; ".join(cookie_parts)

def start_download_with_aria2(url, cookie_header, user_agent, filename, output_directory, current_num):
    print(f"[{current_num}] ACTION: Initiating accelerated download for '{filename}'")
    cmd = [
        ARIA2C_PATH,
        "-x", "16",
        "-s", "16",
        "-k", "5M", 
        "--file-allocation=none", 
        "-d", output_directory, 
        "--header", f"Cookie: {cookie_header}",
        "--header", f"User-Agent: {user_agent}",
        "--header", "Referer: https://drive.google.com/",
        "-o", filename,
        url
    ]
    return subprocess.Popen(cmd)

def combine_media(video_path, audio_path, output_path, current_num):
    print(f"[{current_num}] ACTION: Merging raw files into '{output_path}'")
    cmd = [
        FFMPEG_PATH,
        "-i", video_path,
        "-i", audio_path,
        "-c", "copy",
        output_path,
        "-y" 
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[{current_num}] SUCCESS: Merge complete.")

def handle_response(response):
    try:
        url = response.url
        headers = response.headers
        length = headers.get("content-length", "0")
        size = int(length) if length.isdigit() else 0

        if "videoplayback" in url:
            if "mime=video" in url:
                video_requests.append((url, size))
            if "mime=audio" in url:
                audio_requests.append((url, size))
    except:
        pass

def find_target_directory(base, num):
    if not os.path.exists(base):
        os.makedirs(base, exist_ok=True)
        
    for d in os.listdir(base):
        path = os.path.join(base, d)
        if os.path.isdir(path):
            if re.match(rf"^{num}(st|nd|rd|th)?$", d, re.IGNORECASE):
                return path
                
    new_target = os.path.join(base, str(num))
    os.makedirs(new_target, exist_ok=True)
    return new_target

# Establishes a localized profile folder to remember your Google login state
profile_dir = os.path.join(os.getcwd(), "browser_profile")

with sync_playwright() as p:
    print(f"\n[SYSTEM] Launching platform-agnostic browser context ({browser_choice})...")
    
    # Resolving the correct browser engine and channel based on terminal input
    channel_args = {}
    if browser_choice == "firefox":
        browser_engine = p.firefox
    else:
        browser_engine = p.chromium
        if browser_choice == "edge":
            channel_args = {"channel": "msedge"}
        elif browser_choice == "chrome":
            channel_args = {"channel": "chrome"}

    context = browser_engine.launch_persistent_context(
        user_data_dir=profile_dir,
        headless=False,
        args=["--mute-audio"],
        **channel_args
    )

    for current_num in range(start_num, end_num + 1):
        print(f"\n{'='*50}")
        print(f"[{current_num}] INITIATING PROCESSING FOR VIDEO {current_num}")
        
        target_dir = find_target_directory(base_dir, current_num)
            
        video_filename = f"{current_num}-video.mp4"
        audio_filename = f"{current_num}-audio.m4a"
        combined_filename = f"{current_num}-combined.mp4"
        
        video_path = os.path.join(target_dir, video_filename)
        audio_path = os.path.join(target_dir, audio_filename)
        combined_path = os.path.join(target_dir, combined_filename)

        if os.path.exists(combined_path):
            print(f"[{current_num}] STATUS: Combined video already exists. Skipping entirely.")
            continue

        if os.path.exists(video_path) and os.path.exists(audio_path):
            if os.path.getsize(video_path) > MIN_FILE_SIZE and os.path.getsize(audio_path) > MIN_FILE_SIZE:
                print(f"[{current_num}] STATUS: Pristine raw files found. Bypassing download and combining now...")
                combine_media(video_path, audio_path, combined_path, current_num)
                continue
            else:
                print(f"[{current_num}] WARNING: Existing raw files are smaller than 5MiB. Deleting to try again...")
                os.remove(video_path)
                os.remove(audio_path)

        print(f"[{current_num}] STATUS: Proceeding to network interception...")
        capture_successful = False

        for attempt in range(1, MAX_RETRIES + 1):
            print(f"[{current_num}] STATUS: Attempt {attempt} of {MAX_RETRIES}...")
            video_requests.clear()
            audio_requests.clear()
            video_url, audio_url = None, None

            page = context.new_page()
            page.on("response", handle_response)

            try:
                page.goto(folder_url)
                
                try:
                    page.locator('[role="row"]').first.wait_for(timeout=15000)
                except Exception:
                    print(f"[{current_num}] ERROR: Failed to load Google Drive rows.")
                    page.close()
                    continue

                rows = page.locator('[role="row"]')
                found = None
                str_num = str(current_num)
                pad_num = f"{current_num:02d}"

                for i in range(rows.count()):
                    text = rows.nth(i).inner_text()
                    if text.startswith(str_num) or text.startswith(pad_num):
                        found = rows.nth(i)
                        break

                if not found:
                    print(f"[{current_num}] ERROR: Video {current_num} not found in the Drive folder UI.")
                    page.close()
                    break

                found.dblclick()

                try:
                    page.locator("video").first.wait_for(timeout=10000)
                    page.locator("video").first.click()
                except Exception:
                    pass

                print(f"[{current_num}] STATUS: Waiting 30 SECONDS to capture network packets...")
                page.wait_for_timeout(30000)

                if video_requests and audio_requests:
                    video_requests.sort(key=lambda x: x[1], reverse=True)
                    audio_requests.sort(key=lambda x: x[1], reverse=True)
                    
                    video_url = clean_url(video_requests[0][0])
                    audio_url = clean_url(audio_requests[0][0])
                    user_agent = page.evaluate("navigator.userAgent")
                    cookie_header = cookies_to_header(context.cookies())

                page.close() 

                if not video_url or not audio_url:
                    print(f"[{current_num}] WARNING: Failed to intercept both media URLs. Retrying...")
                    continue

                active_processes = []
                active_processes.append(start_download_with_aria2(video_url, cookie_header, user_agent, video_filename, target_dir, current_num))
                active_processes.append(start_download_with_aria2(audio_url, cookie_header, user_agent, audio_filename, target_dir, current_num))

                print(f"[{current_num}] STATUS: Waiting for concurrent downloads to yield pristine files...")
                for process in active_processes:
                    process.wait()

                v_size = os.path.getsize(video_path) if os.path.exists(video_path) else 0
                a_size = os.path.getsize(audio_path) if os.path.exists(audio_path) else 0

                print(f"[{current_num}] CHECK: Downloaded Video Size: {v_size/1024/1024:.2f} MiB | Downloaded Audio Size: {a_size/1024/1024:.2f} MiB")

                if v_size < MIN_FILE_SIZE or a_size < MIN_FILE_SIZE:
                    print(f"[{current_num}] WARNING: Downloaded files indicate an anomaly. Retrying...")
                    if os.path.exists(video_path): os.remove(video_path)
                    if os.path.exists(audio_path): os.remove(audio_path)
                    continue 
                
                capture_successful = True
                break 

            except Exception as e:
                print(f"[{current_num}] ERROR: An unexpected issue occurred: {e}")
                if not page.is_closed():
                    page.close()

        if capture_successful:
            combine_media(video_path, audio_path, combined_path, current_num)
        else:
            print(f"[{current_num}] ERROR: Failed to yield adequate file sizes. Moving to next...")

    print("\n[SYSTEM] Batch processing paradigm finished successfully.")

"""Extract WhatsApp reference .zip archives and video keyframes via FFmpeg."""

import argparse
import glob
import os
import shutil
import subprocess
import sys
import zipfile


def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_glob = os.path.expandvars(
        r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe"
    )
    matches = glob.glob(winget_glob)
    return matches[0] if matches else None


def extract_media(input_path: str, out_dir: str, fps: float = 0.5) -> None:
    os.makedirs(out_dir, exist_ok=True)
    videos = []

    if os.path.isfile(input_path) and input_path.lower().endswith(".zip"):
        print(f"[extract_media] Extracting zip: {input_path} -> {out_dir}")
        with zipfile.ZipFile(input_path, "r") as zf:
            zf.extractall(out_dir)
        for root, _, files in os.walk(out_dir):
            for fn in files:
                if fn.lower().endswith((".mp4", ".mov", ".mkv", ".avi")):
                    videos.append(os.path.join(root, fn))
    elif os.path.isfile(input_path) and input_path.lower().endswith((".mp4", ".mov", ".mkv", ".avi")):
        videos.append(input_path)
    elif os.path.isdir(input_path):
        for root, _, files in os.walk(input_path):
            for fn in files:
                if fn.lower().endswith((".mp4", ".mov", ".mkv", ".avi")):
                    videos.append(os.path.join(root, fn))
    else:
        raise FileNotFoundError(f"Unsupported or missing input path: {input_path}")

    if not videos:
        print("[extract_media] No video files found; image extraction complete.")
        return

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print("[extract_media] WARNING: ffmpeg not found on PATH or WinGet packages; skipping video frames.", file=sys.stderr)
        return

    frames_dir = os.path.join(out_dir, "video_frames")
    os.makedirs(frames_dir, exist_ok=True)
    for idx, vid in enumerate(videos):
        prefix = f"vid{idx+1}_" if len(videos) > 1 else ""
        pattern = os.path.join(frames_dir, f"{prefix}frame_%02d.jpg")
        cmd = [ffmpeg, "-y", "-i", vid, "-vf", f"fps={fps}", pattern]
        print(f"[extract_media] Extracting keyframes ({fps} fps): {os.path.basename(vid)}")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"[extract_media] Keyframes saved to: {frames_dir}")


def main():
    parser = argparse.ArgumentParser(description="Extract house reference archive and walkthrough video keyframes.")
    parser.add_argument("input_path", help="Path to a .zip archive, video file, or folder")
    parser.add_argument("out_dir", help="Destination references directory")
    parser.add_argument("--fps", type=float, default=0.5, help="Frames per second to sample from video (default: 0.5)")
    args = parser.parse_args()
    extract_media(args.input_path, args.out_dir, args.fps)


if __name__ == "__main__":
    main()

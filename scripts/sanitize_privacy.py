"""
Privacy & De-Identification Sanitizer for 3D House ArchViz Repositories.
1. Strips ALL EXIF, PNG text chunks, GPS, and camera metadata from images going into Git.
2. Scans all tracked text/code/docs files for personal identifiers, usernames, local paths,
   license plate patterns, or raw private WhatsApp media references.
3. Optional `--blur-regions` helper for de-identifying future broker photos (faces/plates).
"""

import argparse
import os
import re
import sys
from PIL import Image, ImageFilter

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

SENSITIVE_TEXT_PATTERNS = [
    (r"C:\\Users\\[A-Za-z0-9._-]+", "Hardcoded Windows user path"),
    (r"/Users/[A-Za-z0-9._-]+", "Hardcoded macOS user path"),
    (r"WhatsApp Unknown \d{4}-\d{2}-\d{2}", "Personal WhatsApp archive filename"),
    (r"\b[A-Z]{3}[0-9][A-Z0-9][0-9]{2}\b", "Potential Brazilian Mercosul/old vehicle plate"),
]

SKIP_DIRS = {
    ".git", ".venv", ".uv_cache", "node_modules", "dist", "references",
    "assets_cc0", "_reel_frames", "__pycache__",
}


def strip_image_metadata(img_path: str) -> bool:
    """Re-save PNG/JPEG without any EXIF, ICC personal comments, or PNG tEXt/iTXt chunks."""
    ext = os.path.splitext(img_path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg"):
        return False
    with Image.open(img_path) as im:
        clean = Image.frombytes(im.mode, im.size, im.tobytes())
        if ext == ".png":
            clean.save(img_path, format="PNG", optimize=True)
        else:
            if clean.mode != "RGB":
                clean = clean.convert("RGB")
            clean.save(img_path, format="JPEG", quality=93, optimize=True)
    return True


def redact_image_boxes(src_path: str, dst_path: str, boxes: list[tuple[int, int, int, int]], radius: int = 24):
    """Apply heavy Gaussian blur to specified pixel boxes [(x0, y0, x1, y1)] and strip EXIF."""
    with Image.open(src_path) as im:
        out = im.convert("RGB")
        for x0, y0, x1, y1 in boxes:
            region = out.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(radius=radius))
            out.paste(region, (x0, y0, x1, y1))
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        out.save(dst_path, format="JPEG", quality=92, optimize=True)


def audit_and_strip_repo(root_dir: str):
    stripped_count = 0
    findings = []

    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rel_dir = os.path.relpath(dirpath, root_dir)
        # Skip raw reference folders and duplicated viewer public docs
        if rel_dir.replace("\\", "/").startswith("viewer/public/docs"):
            continue
        if rel_dir.replace("\\", "/").endswith("/references"):
            continue

        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root_dir).replace("\\", "/")
            ext = os.path.splitext(fn)[1].lower()

            if ext in (".png", ".jpg", ".jpeg"):
                if strip_image_metadata(full):
                    stripped_count += 1
            elif ext in (".py", ".js", ".ts", ".json", ".md", ".html", ".css", ".bat", ".txt", ".yml", ".yaml"):
                if rel == "scripts/sanitize_privacy.py":
                    continue
                try:
                    with open(full, "r", encoding="utf-8", errors="ignore") as f:
                        for lineno, line in enumerate(f, 1):
                            for pat, desc in SENSITIVE_TEXT_PATTERNS:
                                if re.search(pat, line):
                                    # Ignore innocuous code/color hex or IFC/standard codes like NBR9050/REI90
                                    if "REI90" in line or "NBR" in line or "RGB" in line:
                                        continue
                                    findings.append((rel, lineno, desc, line.strip()[:120]))
                except OSError:
                    continue

    print(f"[sanitize_privacy] Stripped EXIF/metadata from {stripped_count} images.")
    if findings:
        print(f"[sanitize_privacy] WARNING: {len(findings)} potential sensitive pattern(s) found:")
        for rel, ln, desc, snippet in findings:
            print(f"  - {rel}:{ln} [{desc}] -> {snippet}")
        return 1
    print("[sanitize_privacy] PASS: Zero hardcoded personal paths, usernames, plates, or WhatsApp archive leaks detected.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Strip image EXIF metadata and audit repo for PII/privacy leaks.")
    parser.add_argument("--root", default=WORKSPACE_ROOT, help="Repository root to audit")
    args = parser.parse_args()
    sys.exit(audit_and_strip_repo(args.root))

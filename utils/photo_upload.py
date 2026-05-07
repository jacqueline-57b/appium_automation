"""
utils/photo_upload.py
=====================
Helpers for seeding the device photo/video library before running automated tests.

iOS Simulator  → xcrun simctl addmedia  (adds files to the Photos app)
Android Emulator → adb push + media scanner broadcast
"""

import glob
import logging
import os
import subprocess
import time

logger = logging.getLogger(__name__)

# ── Supported extensions ──────────────────────────────────────────────────────
IMAGE_EXTS = ("*.jpg", "*.jpeg", "*.png", "*.gif", "*.bmp", "*.webp")
VIDEO_EXTS = ("*.mp4", "*.mov", "*.avi", "*.mkv", "*.3gp")

# Path to the photo/ and video/ directories (sibling of this utils/ folder)
ROOT_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTO_DIR = os.path.join(ROOT_DIR, "photo")
VIDEO_DIR = os.path.join(ROOT_DIR, "video")


def _collect_photos(photo_dir: str = PHOTO_DIR) -> list[str]:
    """Return a sorted list of absolute paths to all images in photo_dir."""
    paths: list[str] = []
    for ext in IMAGE_EXTS:
        paths.extend(glob.glob(os.path.join(photo_dir, ext)))
        paths.extend(glob.glob(os.path.join(photo_dir, ext.upper())))
    return sorted(set(paths))


def _collect_videos(video_dir: str = VIDEO_DIR) -> list[str]:
    """Return a sorted list of absolute paths to all videos in video_dir."""
    paths: list[str] = []
    for ext in VIDEO_EXTS:
        paths.extend(glob.glob(os.path.join(video_dir, ext)))
        paths.extend(glob.glob(os.path.join(video_dir, ext.upper())))
    return sorted(set(paths))


def generate_test_videos(
    video_dir: str = VIDEO_DIR,
    count: int = 20,
    force: bool = False,
) -> list[str]:
    """
    Generate synthetic test videos using ffmpeg (solid-colour clips).

    Each video has a unique colour, resolution (720p or 1080p), and duration
    so the AI Cleaner app treats them as distinct media files.

    Only generates missing files unless *force=True*.

    Returns a list of absolute paths to all videos in video_dir.
    """
    os.makedirs(video_dir, exist_ok=True)

    COLORS = [
        "red", "blue", "green", "yellow", "purple", "orange",
        "cyan", "magenta", "brown", "pink", "coral", "gold",
        "darkblue", "darkgreen", "darkorange", "darkred",
        "lightblue", "lightgreen", "tomato", "olive",
    ]
    DURATIONS   = [8, 12, 6, 15, 10, 8, 20, 5, 10, 12,
                   8, 6, 15, 10, 8, 20, 5, 12, 10, 8]
    RESOLUTIONS = (["1280x720", "1920x1080"] * 10)[:20]

    generated: list[str] = []
    for i in range(min(count, len(COLORS))):
        fname = f"test_video_{i + 1:02d}.mp4"
        fpath = os.path.join(video_dir, fname)
        if os.path.exists(fpath) and not force:
            generated.append(fpath)
            continue

        color = COLORS[i]
        duration = DURATIONS[i]
        resolution = RESOLUTIONS[i]
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi",
            "-i", f"color=c={color}:size={resolution}:rate=30",
            "-t", str(duration),
            "-c:v", "libx264", "-preset", "ultrafast",
            "-an",   # no audio track
            fpath,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            generated.append(fpath)
            logger.info("Generated %s (%s, %ds, colour=%s)", fname, resolution, duration, color)
        else:
            logger.warning("ffmpeg failed for %s: %s", fname, result.stderr[:300])

    existing = _collect_videos(video_dir)
    logger.info("generate_test_videos: %d video(s) ready in %s", len(existing), video_dir)
    return existing


# ─────────────────────────────────────────────────────────────────────────────
# iOS Simulator
# ─────────────────────────────────────────────────────────────────────────────

def upload_photos_to_ios_simulator(
    udid: str,
    photo_dir: str = PHOTO_DIR,
    batch_size: int = 50,
) -> int:
    """
    Add all images in photo_dir to the iOS Simulator's Photos library.

    Uses ``xcrun simctl addmedia <UDID> <file1> <file2> …``

    Parameters
    ----------
    udid       : Simulator UDID (e.g. "0451A9F7-700F-46FE-A8F7-A2F889F84D50")
    photo_dir  : Directory containing the images (default: project's photo/)
    batch_size : Number of files per xcrun call (avoids ARG_MAX limits)

    Returns
    -------
    Number of images successfully submitted to simctl.
    """
    photos = _collect_photos(photo_dir)
    if not photos:
        logger.warning("upload_photos_to_ios_simulator: no images found in %s", photo_dir)
        return 0

    logger.info(
        "iOS Simulator (%s): uploading %d images from %s …",
        udid, len(photos), photo_dir,
    )

    submitted = 0
    for i in range(0, len(photos), batch_size):
        batch = photos[i : i + batch_size]
        cmd = ["xcrun", "simctl", "addmedia", udid] + batch
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.warning(
                "simctl addmedia batch %d failed (rc=%d): %s",
                i // batch_size + 1,
                result.returncode,
                result.stderr.strip(),
            )
        else:
            submitted += len(batch)
            logger.info(
                "  batch %d/%d – submitted %d images (total %d)",
                i // batch_size + 1,
                (len(photos) + batch_size - 1) // batch_size,
                len(batch),
                submitted,
            )
        # Small pause so the simulator's photo daemon can breathe
        time.sleep(0.5)

    logger.info("iOS upload complete. Submitted %d / %d images.", submitted, len(photos))
    # Give the Photos app time to index
    time.sleep(3)
    return submitted


# ─────────────────────────────────────────────────────────────────────────────
# Android Emulator / Device
# ─────────────────────────────────────────────────────────────────────────────

# Destination directory on the Android device
ANDROID_DEST_DIR = "/sdcard/Pictures/TestPhotos"


def upload_photos_to_android(
    device_serial: str,
    photo_dir: str = PHOTO_DIR,
    dest_dir: str = ANDROID_DEST_DIR,
    batch_size: int = 50,
) -> int:
    """
    Push all images from photo_dir to the Android device/emulator and
    trigger the media scanner so the Photos app can see them.

    Parameters
    ----------
    device_serial : adb device serial (e.g. "emulator-5554")
    photo_dir     : Local directory containing the images
    dest_dir      : Remote destination path on the device
    batch_size    : Files per adb push call

    Returns
    -------
    Number of images pushed successfully.
    """
    photos = _collect_photos(photo_dir)
    if not photos:
        logger.warning("upload_photos_to_android: no images found in %s", photo_dir)
        return 0

    logger.info(
        "Android (%s): pushing %d images to %s …",
        device_serial, len(photos), dest_dir,
    )

    # Create destination directory on device
    _adb(device_serial, ["shell", "mkdir", "-p", dest_dir])

    pushed = 0
    for i in range(0, len(photos), batch_size):
        batch = photos[i : i + batch_size]
        cmd = ["push"] + batch + [dest_dir + "/"]
        result = _adb(device_serial, cmd)
        if result.returncode != 0:
            logger.warning(
                "adb push batch %d failed (rc=%d): %s",
                i // batch_size + 1,
                result.returncode,
                result.stderr.strip(),
            )
        else:
            pushed += len(batch)
            logger.info(
                "  batch %d/%d – pushed %d images (total %d)",
                i // batch_size + 1,
                (len(photos) + batch_size - 1) // batch_size,
                len(batch),
                pushed,
            )

    # Trigger media scanner for the destination directory
    _trigger_media_scan(device_serial, dest_dir)

    logger.info("Android upload complete. Pushed %d / %d images.", pushed, len(photos))
    # Give the media scanner time to finish
    time.sleep(3)
    return pushed


def _adb(serial: str, args: list[str]) -> subprocess.CompletedProcess:
    """Run an adb command against a specific device serial."""
    cmd = ["adb", "-s", serial] + args
    return subprocess.run(cmd, capture_output=True, text=True)


def _trigger_media_scan(serial: str, remote_dir: str):
    """
    Tell Android's MediaScanner to index a directory.

    On Android 10+ the broadcast action is deprecated; instead we use
    MediaScannerConnection via a shell command or fall back to the old broadcast.
    """
    logger.info("Triggering media scan for %s on %s …", remote_dir, serial)

    # List pushed files and scan each individually (most reliable across API levels)
    result = _adb(serial, ["shell", "ls", remote_dir])
    if result.returncode == 0:
        files = [f.strip() for f in result.stdout.splitlines() if f.strip()]
        for fname in files:
            path = f"{remote_dir}/{fname}"
            _adb(serial, [
                "shell", "am", "broadcast",
                "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
                "-d", f"file://{path}",
            ])

    # Also try the newer content:// scan (Android 10+)
    _adb(serial, [
        "shell", "am", "broadcast",
        "-a", "android.intent.action.MEDIA_MOUNTED",
        "-d", "file:///sdcard",
    ])
    logger.info("Media scan broadcast sent.")


# ─────────────────────────────────────────────────────────────────────────────
# Android – video upload
# ─────────────────────────────────────────────────────────────────────────────

ANDROID_VIDEO_DEST_DIR = "/sdcard/Movies/TestVideos"


def upload_videos_to_android(
    device_serial: str,
    video_dir: str = VIDEO_DIR,
    dest_dir: str = ANDROID_VIDEO_DEST_DIR,
    batch_size: int = 10,
) -> int:
    """
    Push all videos from video_dir to the Android device/emulator and
    trigger the media scanner so the Gallery app can see them.

    Parameters
    ----------
    device_serial : adb device serial (e.g. "emulator-5554")
    video_dir     : Local directory containing the video files
    dest_dir      : Remote destination path on the device
    batch_size    : Files per adb push call

    Returns
    -------
    Number of videos pushed successfully.
    """
    videos = _collect_videos(video_dir)
    if not videos:
        logger.warning("upload_videos_to_android: no videos found in %s", video_dir)
        return 0

    logger.info(
        "Android (%s): pushing %d video(s) to %s …",
        device_serial, len(videos), dest_dir,
    )

    _adb(device_serial, ["shell", "mkdir", "-p", dest_dir])

    pushed = 0
    total_batches = (len(videos) + batch_size - 1) // batch_size
    for i in range(0, len(videos), batch_size):
        batch = videos[i : i + batch_size]
        cmd = ["push"] + batch + [dest_dir + "/"]
        result = _adb(device_serial, cmd)
        if result.returncode != 0:
            logger.warning(
                "adb push video batch %d failed (rc=%d): %s",
                i // batch_size + 1, result.returncode, result.stderr.strip(),
            )
        else:
            pushed += len(batch)
            logger.info(
                "  video batch %d/%d – pushed %d (total %d)",
                i // batch_size + 1, total_batches, len(batch), pushed,
            )

    _trigger_media_scan(device_serial, dest_dir)

    logger.info("Android video upload complete. Pushed %d / %d.", pushed, len(videos))
    time.sleep(2)
    return pushed

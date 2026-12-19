"""Video I/O utilities: MP4 frame extraction, skeleton/HUD rendering, and MP4 encoding."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# WHAT: Pairs of joint IDs that tell OpenCV which body dots to connect with lines.
# WHY:  YOLO gives us 17 separate dots (0..16); without this map we'd only draw dots, not a skeleton.
COCO_SKELETON_EDGES: List[Tuple[int, int]] = [
    (5, 6),              # Left shoulder <-> Right shoulder
    (5, 7), (7, 9),      # Left arm: shoulder -> elbow -> wrist
    (6, 8), (8, 10),     # Right arm: shoulder -> elbow -> wrist
    (5, 11), (6, 12),    # Torso sides: shoulders -> hips
    (11, 12),            # Left hip <-> Right hip
    (11, 13), (13, 15),  # Left leg: hip -> knee -> ankle
    (12, 14), (14, 16),  # Right leg: hip -> knee -> ankle
]

# WHAT: Color palette constants in BGR (Blue, Green, Red) order.
# WHY:  OpenCV stores colors backwards (BGR instead of RGB), so we define them once here.
COLOR_LIME_BGR = (53, 230, 163)    # Electric lime (#A3E635)
COLOR_CYAN_BGR = (238, 211, 34)    # Cyber cyan (#22D3EE)
COLOR_WHITE_BGR = (245, 245, 245)  # Off-white text
COLOR_DARK_BG_BGR = (15, 15, 15)   # Near-black HUD background


# WHAT: A simple container holding a video's frames along with its speed (fps) and size.
# WHY:  Returning one named object (video.fps, video.frames) is cleaner than returning a raw tuple.
@dataclass
class VideoData:
    frames: List[np.ndarray]
    fps: float
    width: int
    height: int


# WHAT: Open an MP4 file and decode every frame into a list of NumPy images.
# WHY:  YOLO and our math code can't read raw .mp4 files directly—they need pixel arrays.
def read_video_frames(video_path: str | Path, max_width: int = 960) -> VideoData:
    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"Video file not found: {path}")

    # BLOCK 1 — Open the video file like a media player.
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"OpenCV could not open video: {path}")

    try:
        # BLOCK 2 — Read the video's frame rate (frames per second).
        # WHY: We need the original FPS so the annotated output video plays at normal speed.
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0 or np.isnan(fps):
            fps = 30.0  # Safe default if video metadata is missing

        # BLOCK 3 — Loop through the video, reading and resizing one frame at a time.
        # WHY: Shrinking 4K/1080p clips down to 960px wide makes YOLO much faster on CPU.
        frames: List[np.ndarray] = []
        while True:
            ok, frame = cap.read()
            if not ok:
                break  # Reached the end of the video

            h, w = frame.shape[:2]
            if w > max_width:
                scale = max_width / float(w)
                new_size = (max_width, int(round(h * scale)))
                frame = cv2.resize(frame, new_size, interpolation=cv2.INTER_AREA)

            frames.append(frame)

        if not frames:
            raise ValueError(f"Video contains zero readable frames: {path}")

        out_h, out_w = frames[0].shape[:2]
        return VideoData(frames=frames, fps=float(fps), width=out_w, height=out_h)
    finally:
        # BLOCK 4 — Always release the file handle, even if an error happened above.
        cap.release()


# WHAT: Draw the 17-point skeleton, strike-frame highlight, and stats box onto ONE frame.
# WHY:  This creates the visual "coach's replay" so users can see what the AI saw.
def draw_pose_overlay(
    frame: np.ndarray,
    keypoints: Optional[np.ndarray],
    metrics: Optional[Dict[str, str]] = None,
    is_strike_frame: bool = False,
    conf_threshold: float = 0.30,
) -> np.ndarray:
    # Copy the frame so we don't mutate the original image in place.
    canvas = frame.copy()

    # BLOCK 1 — Draw the stick-figure skeleton if YOLO found the kicker in this frame.
    # WHY: We check confidence >= 0.30 so we don't draw wild lines to guessed/occluded joints.
    if keypoints is not None and keypoints.shape == (17, 3):
        for i, j in COCO_SKELETON_EDGES:
            x1, y1, c1 = keypoints[i]
            x2, y2, c2 = keypoints[j]
            if c1 >= conf_threshold and c2 >= conf_threshold:
                cv2.line(
                    canvas,
                    (int(x1), int(y1)),
                    (int(x2), int(y2)),
                    COLOR_CYAN_BGR,
                    thickness=2,
                    lineType=cv2.LINE_AA,
                )

        # Draw dots for joints 5..16 (shoulders down to ankles; skip 0..4 face dots for a clean look).
        for idx in range(5, 17):
            x, y, conf = keypoints[idx]
            if conf >= conf_threshold:
                cv2.circle(
                    canvas,
                    (int(x), int(y)),
                    radius=4,
                    color=COLOR_LIME_BGR,
                    thickness=-1,
                    lineType=cv2.LINE_AA,
                )

    # BLOCK 2 — Flash a bright lime border + label on the exact ball-strike frame.
    # WHY: Helps the goalkeeper instantly spot the moment of foot-to-ball contact.
    if is_strike_frame:
        h, w = canvas.shape[:2]
        cv2.rectangle(canvas, (2, 2), (w - 3, h - 3), COLOR_LIME_BGR, thickness=4)
        cv2.putText(
            canvas,
            "STRIKE FRAME",
            (w - 210, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            COLOR_LIME_BGR,
            2,
            cv2.LINE_AA,
        )

    # BLOCK 3 — Draw a semi-transparent stats box in the top-left corner.
    # WHY: Shows live biomechanical numbers (Torso Lean, Hip Angle, etc.) without blocking the pitch.
    if metrics:
        pad_x, pad_y = 14, 14
        line_h = 24
        box_w = 270
        box_h = 16 + line_h * len(metrics)

        # Blend a solid black box (72%) with the original image (28%) to make it see-through.
        overlay = canvas.copy()
        cv2.rectangle(
            overlay,
            (pad_x, pad_y),
            (pad_x + box_w, pad_y + box_h),
            COLOR_DARK_BG_BGR,
            thickness=-1,
        )
        cv2.addWeighted(overlay, 0.72, canvas, 0.28, 0, canvas)
        cv2.rectangle(
            canvas,
            (pad_x, pad_y),
            (pad_x + box_w, pad_y + box_h),
            COLOR_CYAN_BGR,
            thickness=1,
        )

        # Write each metric label and value inside the HUD box.
        for idx, (label, value) in enumerate(metrics.items()):
            y_pos = pad_y + 24 + idx * line_h
            cv2.putText(
                canvas,
                f"{label}: {value}",
                (pad_x + 10, y_pos),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                COLOR_WHITE_BGR,
                1,
                cv2.LINE_AA,
            )

    return canvas


# WHAT: Save a list of annotated image frames back into a playable .mp4 video file.
# WHY:  The Next.js frontend needs a standard .mp4 file it can stream in a <video> tag.
def write_annotated_video(
    frames: List[np.ndarray],
    output_path: str | Path,
    fps: float,
) -> Path:
    if not frames:
        raise ValueError("Cannot write an empty frame list.")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]

    # BLOCK 1 — Pick a video codec.
    # WHY: Browsers play H.264 ("avc1") natively, whereas OpenCV's default "mp4v" often
    #      shows a black screen in Chrome/Safari. We try "avc1" first and fall back to "mp4v".
    writer: Optional[cv2.VideoWriter] = None
    used_codec = ""
    for codec in ("avc1", "mp4v"):
        fourcc = cv2.VideoWriter_fourcc(*codec)
        candidate = cv2.VideoWriter(str(out_path), fourcc, fps, (w, h))
        if candidate.isOpened():
            writer = candidate
            used_codec = codec
            break
        candidate.release()

    if writer is None:
        raise RuntimeError(f"Failed to initialize VideoWriter for {out_path}")

    # BLOCK 2 — Write every frame into the video file, then close the writer cleanly.
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()

    # BLOCK 3 — If OpenCV had to fall back to mp4v (common on Linux/Docker),
    # transcode to H.264 (libx264) via ffmpeg so Chrome/Brave/Safari play it natively.
    if used_codec == "mp4v" and shutil.which("ffmpeg"):
        tmp_path = out_path.with_suffix(".tmp.mp4")
        out_path.replace(tmp_path)
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(tmp_path),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            tmp_path.unlink(missing_ok=True)
        except Exception:
            if tmp_path.exists() and not out_path.exists():
                tmp_path.replace(out_path)

    return out_path

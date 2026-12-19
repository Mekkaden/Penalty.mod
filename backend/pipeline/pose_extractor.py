"""YOLO Pose inference and primary-kicker tracking across video frames."""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np
from ultralytics import YOLO

PRIMARY_MODEL_NAME = "yolo26n-pose.pt"
FALLBACK_MODEL_NAME = "yolo11n-pose.pt"
LEFT_ANKLE, RIGHT_ANKLE = 15, 16


# WHAT: Load the YOLO Pose AI model into memory (and remember it with @lru_cache).
# WHY:  Loading a neural network from disk takes ~1-2 seconds. Caching it means
#       we load it ONCE when the app starts, instead of reloading it on every video.
@lru_cache(maxsize=1)
def load_pose_model() -> YOLO:
    for model_name in (PRIMARY_MODEL_NAME, FALLBACK_MODEL_NAME):
        try:
            return YOLO(model_name)
        except Exception:
            continue
    raise RuntimeError(
        f"Could not load either {PRIMARY_MODEL_NAME} or {FALLBACK_MODEL_NAME}."
    )


# WHAT: Holds one tracked person's poses and box sizes across the video.
# WHY:  We track ALL people first, then pick the kicker at the end so we never
#       get fooled by stationary defenders standing closer to the camera on Frame 1.
@dataclass
class _PersonTrack:
    last_center: Tuple[float, float]
    last_frame: int
    poses_by_frame: Dict[int, np.ndarray] = field(default_factory=dict)
    areas: List[float] = field(default_factory=list)


def _box_center(box_xyxy: np.ndarray) -> Tuple[float, float]:
    left, top, right, bottom = box_xyxy
    return float((left + right) * 0.5), float((top + bottom) * 0.5)


def _box_area(box_xyxy: np.ndarray) -> float:
    left, top, right, bottom = box_xyxy
    return max(0.0, float(right - left)) * max(0.0, float(bottom - top))


# WHAT: Score a person track by (ankle movement) * sqrt(box area).
# WHY:  Stationary foreground defenders have huge boxes but ~0 ankle motion.
#       Distant goalkeepers have tiny boxes. The kicker has BOTH motion AND size.
def _score_kicker_track(track: _PersonTrack, conf_threshold: float = 0.30) -> float:
    sorted_frames = sorted(track.poses_by_frame.keys())
    if len(sorted_frames) < 3:
        return 0.0

    total_ankle_motion = 0.0
    for i in range(1, len(sorted_frames)):
        prev_kp = track.poses_by_frame[sorted_frames[i - 1]]
        curr_kp = track.poses_by_frame[sorted_frames[i]]
        for ankle_idx in (LEFT_ANKLE, RIGHT_ANKLE):
            x1, y1, c1 = prev_kp[ankle_idx]
            x2, y2, c2 = curr_kp[ankle_idx]
            if c1 >= conf_threshold and c2 >= conf_threshold:
                total_ankle_motion += float(np.hypot(x2 - x1, y2 - y1))

    median_area = float(np.median(track.areas)) if track.areas else 0.0
    return total_ankle_motion * float(np.sqrt(max(median_area, 1.0)))


# WHAT: Run YOLO Pose on every frame, track all players, and return ONLY the kicker's poses.
# WHY:  Scoring tracks after seeing the whole clip prevents locking onto stationary defenders
#       in wide broadcast angles while keeping behind-the-taker clips 100% intact.
def extract_kicker_poses(
    frames: List[np.ndarray],
    model: Optional[YOLO] = None,
    conf: float = 0.35,
) -> List[Optional[np.ndarray]]:
    if not frames:
        return []

    pose_model = model or load_pose_model()
    frame_width = frames[0].shape[1]
    max_jump_px = 0.20 * float(frame_width)

    tracks: List[_PersonTrack] = []

    # BLOCK 1 — Detect all people in each frame and link them to existing tracks by proximity.
    for frame_idx, frame in enumerate(frames):
        results = pose_model.predict(frame, conf=conf, device="cpu", verbose=False)
        result = results[0]

        if result.boxes is None or result.keypoints is None or len(result.boxes) == 0:
            continue

        boxes_xyxy = result.boxes.xyxy.cpu().numpy()
        kps_data = result.keypoints.data.cpu().numpy()

        used_track_ids = set()
        for person_idx in range(len(boxes_xyxy)):
            box = boxes_xyxy[person_idx]
            cx, cy = _box_center(box)
            area = _box_area(box)
            kp = kps_data[person_idx].astype(np.float32)

            # Find the closest active track seen within the last 10 frames
            best_track_idx: Optional[int] = None
            best_dist = float("inf")
            for t_idx, track in enumerate(tracks):
                if t_idx in used_track_ids or (frame_idx - track.last_frame) > 10:
                    continue
                dist = float(np.hypot(cx - track.last_center[0], cy - track.last_center[1]))
                if dist < best_dist and dist <= max_jump_px:
                    best_dist = dist
                    best_track_idx = t_idx

            if best_track_idx is not None:
                used_track_ids.add(best_track_idx)
                tracks[best_track_idx].last_center = (cx, cy)
                tracks[best_track_idx].last_frame = frame_idx
                tracks[best_track_idx].poses_by_frame[frame_idx] = kp
                tracks[best_track_idx].areas.append(area)
            else:
                tracks.append(
                    _PersonTrack(
                        last_center=(cx, cy),
                        last_frame=frame_idx,
                        poses_by_frame={frame_idx: kp},
                        areas=[area],
                    )
                )

    if not tracks:
        return [None] * len(frames)

    # BLOCK 2 — Pick the track with the highest (ankle motion * sqrt(box area)) score.
    best_track = max(tracks, key=_score_kicker_track)
    return [best_track.poses_by_frame.get(i) for i in range(len(frames))]

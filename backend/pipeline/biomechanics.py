"""Deterministic kinematics & trigonometry to extract penalty biomechanics from poses."""

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

# COCO keypoint indices we need for football biomechanics
LEFT_SHOULDER, RIGHT_SHOULDER = 5, 6
LEFT_HIP, RIGHT_HIP = 11, 12
LEFT_ANKLE, RIGHT_ANKLE = 15, 16


# WHAT: A clean data bundle holding all biomechanical numbers extracted from ONE penalty clip.
# WHY:  Makes it easy to pass one clip's stats to the database, HUD overlay, and Decision Tree.
@dataclass
class ClipBiomechanics:
    strike_frame_idx: int       # Frame number where the foot strikes the ball
    torso_lean_deg: float       # Degrees the upper body leans left(-) or right(+) from vertical
    hip_angle_deg: float        # Hip-line orientation angle at the moment of strike
    approach_angle_deg: float   # Angle of the player's run-up path toward the ball
    velocity_drop_pct: float    # Largest % drop in run-up speed (measures hesitation/stutter)
    stutter_flag: bool          # True if run-up velocity dropped > 40% (Keeper-Dependent tell)


# WHAT: Safely grab (x, y) pixel coordinates of a joint if YOLO is confident enough.
# WHY:  If YOLO couldn't see an ankle clearly (conf < 0.30), returning None prevents garbage math.
def _get_point(
    keypoints: Optional[np.ndarray],
    joint_idx: int,
    conf_threshold: float = 0.30,
) -> Optional[Tuple[float, float]]:
    if keypoints is None:
        return None
    x, y, conf = keypoints[joint_idx]
    if conf < conf_threshold:
        return None
    return float(x), float(y)


# WHAT: Find the midpoint (x, y) between two joints (e.g., midpoint between Left & Right Hip).
# WHY:  A player's center of mass is approximated by their mid-hip; upper body by mid-shoulder.
def _midpoint(
    p1: Optional[Tuple[float, float]],
    p2: Optional[Tuple[float, float]],
) -> Optional[Tuple[float, float]]:
    if p1 is None or p2 is None:
        return None
    return (p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5


# WHAT: Smooth out a 1D list of frame-by-frame speeds using a tiny 3-frame moving average.
# WHY:  YOLO keypoints can jitter by 2-3 pixels between frames; smoothing stops false spikes.
def _smooth_series(values: List[float], window: int = 3) -> np.ndarray:
    arr = np.array(values, dtype=np.float32)
    if len(arr) < window:
        return arr
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(arr, kernel, mode="same")


# WHAT: Find the exact frame index where the kicker's foot strikes the ball.
# WHY:  Torso lean and hip angle only matter at the moment of impact—not while walking up.
def detect_strike_frame(
    poses: List[Optional[np.ndarray]],
    fps: float,
) -> int:
    if len(poses) < 2:
        return 0

    # BLOCK 1 — Measure how fast EITHER ankle moves from frame t-1 to frame t.
    # WHY: Right as the striker swings to kick, the kicking ankle hits its maximum speed.
    ankle_speeds: List[float] = [0.0]
    for t in range(1, len(poses)):
        best_speed = 0.0
        for ankle_idx in (LEFT_ANKLE, RIGHT_ANKLE):
            p_prev = _get_point(poses[t - 1], ankle_idx)
            p_curr = _get_point(poses[t], ankle_idx)
            if p_prev is not None and p_curr is not None:
                dist_px = float(np.hypot(p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]))
                speed = dist_px * fps
                if speed > best_speed:
                    best_speed = speed
        ankle_speeds.append(best_speed)

    # BLOCK 2 — Smooth the speed curve and pick the frame with the highest peak.
    smoothed = _smooth_series(ankle_speeds, window=3)
    if float(np.max(smoothed)) <= 0.0:
        return len(poses) // 2  # Fallback to middle frame if ankles were never visible

    return int(np.argmax(smoothed))


# WHAT: Compute how many degrees the striker's torso leans left (-) or right (+) at strike.
# WHY:  Leaning back/away often opens the body for a placed corner shot; upright = power.
def _compute_torso_lean_deg(keypoints: Optional[np.ndarray]) -> float:
    mid_shoulder = _midpoint(
        _get_point(keypoints, LEFT_SHOULDER),
        _get_point(keypoints, RIGHT_SHOULDER),
    )
    mid_hip = _midpoint(
        _get_point(keypoints, LEFT_HIP),
        _get_point(keypoints, RIGHT_HIP),
    )
    if mid_shoulder is None or mid_hip is None:
        return 0.0

    # Image Y grows downward, so (hip_y - shoulder_y) is positive "upward" height.
    dx = mid_shoulder[0] - mid_hip[0]
    dy_up = mid_hip[1] - mid_shoulder[1]
    return round(float(np.degrees(np.arctan2(dx, max(dy_up, 1e-5)))), 2)


# WHAT: Compute the hip-line orientation angle (degrees) at the strike frame.
# WHY:  "Opening the hips" (>15 deg) is a classic biomechanical tell for where the shot goes.
def _compute_hip_angle_deg(keypoints: Optional[np.ndarray]) -> float:
    l_hip = _get_point(keypoints, LEFT_HIP)
    r_hip = _get_point(keypoints, RIGHT_HIP)
    if l_hip is None or r_hip is None:
        return 0.0

    dx = r_hip[0] - l_hip[0]
    dy = r_hip[1] - l_hip[1]
    angle = float(np.degrees(np.arctan2(dy, dx)))
    # Wrap into [-90, +90] so viewing from behind/side never flips ~0 deg to +-180 deg
    if angle > 90.0:
        angle -= 180.0
    elif angle < -90.0:
        angle += 180.0
    return round(angle, 2)


# WHAT: Compute the overall angle of the striker's run-up path into the ball.
# WHY:  Wide diagonal run-ups create different natural shot angles than straight-on run-ups.
def _compute_approach_angle_deg(
    poses: List[Optional[np.ndarray]],
    strike_idx: int,
) -> float:
    hip_points: List[Tuple[float, float]] = []
    for t in range(0, min(strike_idx + 1, len(poses))):
        mid_hip = _midpoint(
            _get_point(poses[t], LEFT_HIP),
            _get_point(poses[t], RIGHT_HIP),
        )
        if mid_hip is not None:
            hip_points.append(mid_hip)

    if len(hip_points) < 2:
        return 0.0

    start_hip = hip_points[0]
    end_hip = hip_points[-1]
    dx = end_hip[0] - start_hip[0]
    dy_up = start_hip[1] - end_hip[1]  # Positive when running toward the goal (up-screen)
    return round(float(np.degrees(np.arctan2(dx, max(abs(dy_up), 1e-5)))), 2)


# WHAT: Measure if the striker suddenly slowed down mid-run-up (a stutter-step / feint).
# WHY:  A >40% velocity drop separates "Keeper-Dependent" takers from "Power" takers.
def _detect_stutter_step(
    poses: List[Optional[np.ndarray]],
    strike_idx: int,
    fps: float,
    drop_threshold_pct: float = 40.0,
) -> Tuple[float, bool]:
    # BLOCK 1 — Collect the player's center-of-mass (mid-hip) position up to the strike frame.
    hip_positions: List[Optional[Tuple[float, float]]] = [
        _midpoint(_get_point(poses[t], LEFT_HIP), _get_point(poses[t], RIGHT_HIP))
        for t in range(0, min(strike_idx + 1, len(poses)))
    ]

    # BLOCK 2 — Compute frame-to-frame run-up speeds.
    speeds: List[float] = []
    for t in range(1, len(hip_positions)):
        p_prev, p_curr = hip_positions[t - 1], hip_positions[t]
        if p_prev is not None and p_curr is not None:
            dist = float(np.hypot(p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]))
            speeds.append(dist * fps)

    if len(speeds) < 4:
        return 0.0, False

    # BLOCK 3 — Smooth speeds, find peak run-up speed, and measure the biggest drop AFTER it.
    smoothed = _smooth_series(speeds, window=3)
    peak_idx = int(np.argmax(smoothed[:-1]))  # Peak before the final frame
    peak_speed = float(smoothed[peak_idx])
    if peak_speed <= 1e-5:
        return 0.0, False

    min_after_peak = float(np.min(smoothed[peak_idx + 1 :]))
    drop_pct = max(0.0, ((peak_speed - min_after_peak) / peak_speed) * 100.0)
    drop_pct = round(drop_pct, 2)
    return drop_pct, bool(drop_pct > drop_threshold_pct)


# WHAT: Main entry point for this file — converts a clip's pose sequence into 5 metrics.
# WHY:  Gives main.py and pattern_miner.py one clean function to call per penalty clip.
def analyze_clip_biomechanics(
    poses: List[Optional[np.ndarray]],
    fps: float,
) -> ClipBiomechanics:
    strike_idx = detect_strike_frame(poses, fps)
    strike_pose = poses[strike_idx] if poses else None

    torso_lean = _compute_torso_lean_deg(strike_pose)
    hip_angle = _compute_hip_angle_deg(strike_pose)
    approach_angle = _compute_approach_angle_deg(poses, strike_idx)
    velocity_drop_pct, stutter_flag = _detect_stutter_step(poses, strike_idx, fps)

    return ClipBiomechanics(
        strike_frame_idx=strike_idx,
        torso_lean_deg=torso_lean,
        hip_angle_deg=hip_angle,
        approach_angle_deg=approach_angle,
        velocity_drop_pct=velocity_drop_pct,
        stutter_flag=stutter_flag,
    )

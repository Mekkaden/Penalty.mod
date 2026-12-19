"""FastAPI REST API: clip upload, CV/ML pipeline execution, scouting dossier & video streaming."""

import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from database import (
    close_pool,
    get_clip,
    get_clips_for_player,
    get_or_create_player,
    get_player,
    init_db,
    insert_clip,
    list_players,
)
from pipeline.biomechanics import analyze_clip_biomechanics
from pipeline.pattern_miner import ClipFeatureRow, mine_scouting_summary
from pipeline.pose_extractor import extract_kicker_poses, load_pose_model
from pipeline.video_io import draw_pose_overlay, read_video_frames, write_annotated_video

# WHAT: Folder paths where raw uploaded clips and skeleton-annotated MP4s are stored.
# WHY:  Keeping videos on disk (instead of inside Postgres) keeps the database fast & small.
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
ANNOTATED_DIR = BASE_DIR / "data" / "annotated"

# The 6 valid zones on our 3x2 goal grid
VALID_ZONES = {
    "Top-Left",
    "Top-Center",
    "Top-Right",
    "Bottom-Left",
    "Bottom-Center",
    "Bottom-Right",
}


# WHAT: Startup and shutdown hook for FastAPI.
# WHY:  Creates folders & Postgres tables and pre-loads YOLO ONCE at startup
#       so the very first user upload doesn't have to wait for model loading.
@asynccontextmanager
async def lifespan(app: FastAPI):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ANNOTATED_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    load_pose_model()
    yield
    close_pool()


app = FastAPI(
    title="Automated Goalkeeper Scouting Engine",
    version="1.0.0",
    lifespan=lifespan,
)

# WHAT: Allow the Next.js frontend (localhost:3000) to call this FastAPI server (localhost:8000).
# WHY:  Browsers block cross-port API calls by default unless CORS headers are enabled.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# WHAT: Simple health check endpoint.
# WHY:  Lets us (or Docker/monitoring) verify the API is alive.
@app.get("/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


# WHAT: Return all scouted players and how many clips each has.
# WHY:  Powers the home page player roster in Next.js.
@app.get("/players")
def get_players() -> List[Dict[str, Any]]:
    return list_players()


# WHAT: Upload ONE penalty clip (.mp4), run the full CV/Math pipeline, and save to Postgres.
# WHY:  Defined as `def` (not `async def`) so FastAPI runs heavy CPU work (YOLO + OpenCV)
#       in a background threadpool without freezing other API requests.
@app.post("/clips/analyze")
def analyze_clip(
    player_name: str = Form(...),
    goal_zone: str = Form(...),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    # BLOCK 1 — Validate inputs before doing any heavy video work.
    if goal_zone not in VALID_ZONES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid goal_zone '{goal_zone}'. Must be one of {sorted(VALID_ZONES)}.",
        )
    if not player_name.strip():
        raise HTTPException(status_code=400, detail="player_name cannot be empty.")

    filename = file.filename or "clip.mp4"
    if not filename.lower().endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Only .mp4 video clips are supported.")

    # BLOCK 2 — Save the uploaded MP4 to disk with a unique UUID filename.
    # WHY: UUID prevents filename collisions if two users both upload "penalty1.mp4".
    clip_uid = uuid.uuid4().hex[:12]
    raw_path = RAW_DIR / f"{clip_uid}.mp4"
    annotated_path = ANNOTATED_DIR / f"{clip_uid}_skeleton.mp4"

    with raw_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # BLOCK 3 — Run our 3 CV/Math pipeline stages (Video I/O -> YOLO Pose -> Biomechanics).
    try:
        video = read_video_frames(raw_path)
        poses = extract_kicker_poses(video.frames)
        bio = analyze_clip_biomechanics(poses, video.fps)

        # Build the live HUD text shown in the top-left corner of the annotated video
        hud_metrics = {
            "Zone": goal_zone,
            "Torso Lean": f"{bio.torso_lean_deg:+.1f} deg",
            "Hip Angle": f"{bio.hip_angle_deg:+.1f} deg",
            "Approach": f"{bio.approach_angle_deg:+.1f} deg",
            "Stutter": f"YES ({bio.velocity_drop_pct:.0f}% drop)" if bio.stutter_flag else "NO",
        }

        # Paint the skeleton + HUD onto every frame, flashing lime on the strike frame
        annotated_frames = [
            draw_pose_overlay(
                frame=frame,
                keypoints=poses[i],
                metrics=hud_metrics,
                is_strike_frame=(i == bio.strike_frame_idx),
            )
            for i, frame in enumerate(video.frames)
        ]
        write_annotated_video(annotated_frames, annotated_path, video.fps)
    except Exception as exc:
        raw_path.unlink(missing_ok=True)
        annotated_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Pipeline failed: {exc}") from exc

    # BLOCK 4 — Save the player & extracted biomechanical metrics in PostgreSQL.
    player = get_or_create_player(player_name)
    clip_row = insert_clip(
        player_id=player["id"],
        goal_zone=goal_zone,
        raw_video_path=str(raw_path),
        annotated_video_path=str(annotated_path),
        strike_frame_idx=bio.strike_frame_idx,
        torso_lean_deg=bio.torso_lean_deg,
        hip_angle_deg=bio.hip_angle_deg,
        approach_angle_deg=bio.approach_angle_deg,
        velocity_drop_pct=bio.velocity_drop_pct,
        stutter_flag=bio.stutter_flag,
    )

    return {"player": player, "clip": clip_row}


# WHAT: Build and return the full 1-page Goalkeeper Scouting Dossier for one player.
# WHY:  Aggregates all clips from Postgres, runs the Decision Tree rule miner,
#       and returns heatmap counts + strategy + Tell rules + clip replay URLs.
@app.get("/players/{player_id}/dossier")
def get_player_dossier(player_id: int) -> Dict[str, Any]:
    player = get_player(player_id)
    if player is None:
        raise HTTPException(status_code=404, detail="Player not found.")

    clips = get_clips_for_player(player_id)

    # Convert DB rows into pure feature objects for pattern_miner.py
    feature_rows = [
        ClipFeatureRow(
            torso_lean_deg=float(c["torso_lean_deg"]),
            hip_angle_deg=float(c["hip_angle_deg"]),
            approach_angle_deg=float(c["approach_angle_deg"]),
            velocity_drop_pct=float(c["velocity_drop_pct"]),
            stutter_flag=bool(c["stutter_flag"]),
            goal_zone=str(c["goal_zone"]),
        )
        for c in clips
    ]
    summary = mine_scouting_summary(feature_rows)

    # Ensure all 6 zones exist in zone_counts (with 0 default) so the 3x2 grid never breaks
    full_zone_counts = {zone: summary.zone_counts.get(zone, 0) for zone in sorted(VALID_ZONES)}

    return {
        "player": player,
        "total_clips": len(clips),
        "strategy": summary.strategy,
        "stutter_rate_pct": summary.stutter_rate_pct,
        "zone_counts": full_zone_counts,
        "rules": [
            {
                "rule_text": r.rule_text,
                "predicted_zone": r.predicted_zone,
                "confidence_pct": r.confidence_pct,
                "clip_count": r.clip_count,
            }
            for r in summary.rules
        ],
        "clips": [
            {
                "id": c["id"],
                "goal_zone": c["goal_zone"],
                "strike_frame_idx": c["strike_frame_idx"],
                "torso_lean_deg": c["torso_lean_deg"],
                "hip_angle_deg": c["hip_angle_deg"],
                "approach_angle_deg": c["approach_angle_deg"],
                "velocity_drop_pct": c["velocity_drop_pct"],
                "stutter_flag": c["stutter_flag"],
                "video_url": f"/clips/{c['id']}/video",
                "created_at": c["created_at"],
            }
            for c in clips
        ],
    }


# WHAT: Stream an annotated skeleton MP4 file to the browser.
# WHY:  FastAPI's FileResponse automatically supports HTTP Range requests (seeking/scrubbing).
@app.get("/clips/{clip_id}/video")
def stream_annotated_video(clip_id: int) -> FileResponse:
    clip = get_clip(clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found.")

    video_path = Path(clip["annotated_video_path"])
    if not video_path.exists():
        # Fallback for clips uploaded on host Mac vs inside Linux Docker (/app/data/annotated)
        video_path = ANNOTATED_DIR / video_path.name
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Annotated video file missing on disk.")

    return FileResponse(path=video_path, media_type="video/mp4", filename=video_path.name)

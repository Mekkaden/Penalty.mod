# keeper-tell

A penalty-kick biomechanics and scouting tool for goalkeepers.

Analysts normally scrub through 15 to 20 penalty clips of an opposing striker by hand to figure out their habits. `keeper-tell` automates the repetitive part: you upload short `.mp4` clips of a player, tag which of the 6 goal zones each shot went into, and get back skeleton-tracked replays, a shot-distribution heatmap, and plain-English `IF -> THEN` rules mined from their body mechanics at impact.

## How It Works

Each uploaded clip runs through a four-stage Python pipeline before being stored in PostgreSQL:

1. **Frame Extraction (`backend/pipeline/video_io.py`)**
   Decodes the `.mp4` with OpenCV and caps frame width at `960px` so CPU pose inference stays fast without losing limb detail.
2. **Pose Tracking (`backend/pipeline/pose_extractor.py`)**
   Runs pre-trained YOLO-Pose (`yolo26n-pose.pt` with fallback to `yolo11n-pose.pt`) to get 17 COCO keypoints per person. Because broadcast clips often include stationary defenders closer to the camera than the taker, tracks are scored across the clip by `total_ankle_motion * sqrt(median_box_area)` to lock onto the actual kicker.
3. **Kinematics (`backend/pipeline/biomechanics.py`)**
   Finds the ball-strike frame via smoothed peak ankle velocity, then computes:
   - `torso_lean_deg`: upper-body lean relative to vertical at strike
   - `hip_angle_deg`: hip-line tilt at strike (wrapped to `[-90, +90]` degrees)
   - `approach_angle_deg`: run-up trajectory angle
   - `velocity_drop_pct`: largest post-peak drop in run-up speed (`> 40%` flags a stutter-step)
4. **Rule Mining (`backend/pipeline/pattern_miner.py`)**
   Classifies the taker as `Keeper-Dependent` (>= 40% stutter rate) or `Keeper-Independent / Power`, then fits a depth-limited `DecisionTreeClassifier` (`max_depth=2` or `3`, `min_samples_leaf=2` for 6+ clips) across the player's clips and walks the tree to output readable `IF -> THEN` rules.

## Stack

- **Computer Vision & ML:** `opencv-python`, `ultralytics` (YOLO-Pose on CPU), `numpy`, `scikit-learn`
- **API:** `FastAPI`, `uvicorn`, `python-multipart`
- **Database:** PostgreSQL 16 (via Docker Compose) and `psycopg` / `psycopg_pool`
- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind CSS

## Local Setup

### 1. Start PostgreSQL

```bash
docker compose up -d
```

Postgres runs on `localhost:5433` (mapped from `5432` to avoid colliding with any local macOS Postgres instance).

### 2. Start the Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 3. Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` (or whichever port Next.js prints), enter a player name, add `.mp4` clips, tag each shot's goal zone, and run the analysis.

## Known Limitations

- **Camera angle:** 2D monocular angles are not 3D-calibrated. Behind-the-taker clips give clean, consistent `torso_lean` and `hip_angle` readings; wide broadcast angles with foreground defenders can still confuse 2D tracking or distort perspective.
- **Small sample size:** With 5 to 15 clips per player, the shallow Decision Tree acts as an interpretable pattern summarizer for matchday prep rather than a generalizable out-of-sample predictor.
- **Manual zone tagging:** Shot outcomes (`Top/Bottom` x `Left/Center/Right`) are tagged with one click at upload time so noisy ball-tracking doesn't corrupt the rule miner.

## License

MIT — see [LICENSE](LICENSE).

# Penalty.mod

Goalkeepers do not lose penalty shootouts because they lack reflexes. They lose because they have to guess.

`Penalty.mod` turns 5 to 15 raw penalty clips of a striker into a single-page scouting dossier: where they aim, whether they wait for the keeper to dive, and which body mechanics give away their corner right before impact.

---

## The Flow at a Glance

```text
  [Raw .mp4 Clips] + [1-Click Goal Zone Tag]
                      │
                      ▼
  ┌──────────────────────────────────────────────────────────┐
  │ 1. OpenCV      Decode & resize frames (max 960px wide)   │
  │ 2. YOLO-Pose   Track all players, lock onto the kicker   │
  │ 3. Kinematics  Find strike frame -> torso lean, hip tilt │
  │                & run-up speed drop (stutter detection)   │
  │ 4. Renderer    Burn 17-point skeleton + HUD to H.264 MP4 │
  └──────────────────────────────────────────────────────────┘
                      │
                      ▼
  [PostgreSQL] ──► [Shallow Decision Tree] ──► [Goalkeeper Dossier]
```

**Example output mined from real Harry Kane clips:**

```text
Strategy: Keeper-Dependent (54.5% stutter)
IF torso lean > 2.4° AND torso lean <= 29.7° AND run-up velocity drop > 41.5%
   -> Bottom-Left (100% of 3 clips)
```

---

## What It Generates Per Player

- **3x2 Goal-Zone Heatmap:** Shot distribution across `Top/Bottom` x `Left/Center/Right` from the goalkeeper's perspective.
- **Strategy Classification:** Flags `Keeper-Dependent` takers (stutter-step / run-up speed drop > 40% in at least 40% of clips) vs. `Keeper-Independent / Power` takers.
- **Interpretable "Tell" Rules:** Plain-English `IF -> THEN` rules backed by clip counts and confidence percentages.
- **Annotated Skeleton Replay:** Frame-by-frame `.mp4` playback with the 17-point COCO skeleton, live telemetry HUD, and a highlighted `STRIKE FRAME` at peak ankle velocity.

---

## Inside the Pipeline

| Stage | File | What It Actually Does |
| :--- | :--- | :--- |
| **Video I/O** | `backend/pipeline/video_io.py` | Reads `.mp4` frames, downscales to `960px` width for CPU speed, draws the skeleton/HUD overlay, and encodes browser-playable `avc1` (H.264) video. |
| **Kicker Lock** | `backend/pipeline/pose_extractor.py` | Runs `yolo26n-pose.pt` (or `yolo11n-pose.pt` fallback) on CPU. Tracks every person across the clip and picks the kicker via `total_ankle_motion * sqrt(median_box_area)` so stationary foreground defenders are ignored. |
| **Biomechanics** | `backend/pipeline/biomechanics.py` | Detects the strike frame via smoothed peak ankle speed, then computes `torso_lean_deg`, `hip_angle_deg` (wrapped to `[-90, +90]`), `approach_angle_deg`, and `velocity_drop_pct`. |
| **Pattern Miner** | `backend/pipeline/pattern_miner.py` | Trains a depth-limited `DecisionTreeClassifier` (`max_depth=2` or `3`, `min_samples_leaf=2` for 6+ clips) and walks the tree via DFS to format readable rules. |
| **Persistence & API** | `backend/database.py`, `backend/main.py` | Stores players, clip paths, and metrics in PostgreSQL 16 (`psycopg_pool`). Heavy CV work runs in FastAPI's sync threadpool; replays stream via HTTP `Range` responses. |
| **Frontend** | `frontend/src/` | Next.js 14 (App Router), TypeScript, and Tailwind CSS matte-black scouting UI. |

---

## Running Locally

### Option A: One Command with Docker (Recommended)

Starts PostgreSQL, the FastAPI backend, and the Next.js frontend together:

```bash
docker compose up --build
```

Then open `http://localhost:3000` (API docs at `http://localhost:8000/docs`).

### Option B: Manual Local Setup

#### 1. Start PostgreSQL (Docker)

```bash
docker compose up -d
```

Runs Postgres 16 on `localhost:5433` (mapped from `5432` so it does not conflict with an existing local Postgres service).

### 2. Start the FastAPI Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 3. Start the Next.js Frontend

```bash
cd frontend
npm install
npm run dev
```

Open the URL printed by Next.js (typically `http://localhost:3000`), enter a striker's name, drop in 5 to 15 short `.mp4` clips, tag each shot's zone, and click **Analyze**.

---

## Honest Limitations

- **Camera perspective:** Uncalibrated 2D broadcast clips are sensitive to camera angle. Behind-the-taker clips produce clean `torso_lean` and `hip_angle` readings; wide side-broadcast clips with foreground defenders can still confuse 2D tracking.
- **Small sample size:** With 5 to 15 clips per player, the Decision Tree is an exploratory pattern summarizer for matchday prep, not a statistically generalized predictor.
- **Manual zone labels:** Shot outcomes are tagged with one click at upload time so noisy ball-tracking does not poison the rule miner.

---

## License

MIT — see [LICENSE](LICENSE).

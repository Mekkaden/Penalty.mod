"""PostgreSQL schema, connection pooling, and CRUD helpers using Psycopg 3."""

import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# WHAT: Load environment variables from a .env file if one exists.
# WHY:  Keeps database passwords out of source code in real deployments.
load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://scouting:scouting_dev@localhost:5433/penalty_analyser",
)

# Module-level connection pool (created once on startup, reused across requests)
_pool: Optional[ConnectionPool] = None


# WHAT: Return the shared PostgreSQL connection pool (creating it the first time).
# WHY:  Opening a new TCP connection to Postgres on every request is slow (~30ms);
#       a pool keeps 1-5 warm connections ready to borrow in microseconds.
def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            conninfo=DATABASE_URL,
            min_size=1,
            max_size=5,
            kwargs={"row_factory": dict_row},  # Return rows as dicts instead of tuples
        )
    return _pool


# WHAT: Gracefully close all open PostgreSQL connections when the API shuts down.
# WHY:  Prevents lingering idle connections inside the Postgres container.
def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


# WHAT: Create the `players` and `clips` tables (and index) if they don't exist yet.
# WHY:  Makes the app self-bootstrapping—just start Postgres + FastAPI and tables are ready.
def init_db() -> None:
    schema_sql = """
    CREATE TABLE IF NOT EXISTS players (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS clips (
        id SERIAL PRIMARY KEY,
        player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
        goal_zone TEXT NOT NULL,
        raw_video_path TEXT NOT NULL,
        annotated_video_path TEXT NOT NULL,
        strike_frame_idx INTEGER NOT NULL,
        torso_lean_deg REAL NOT NULL,
        hip_angle_deg REAL NOT NULL,
        approach_angle_deg REAL NOT NULL,
        velocity_drop_pct REAL NOT NULL,
        stutter_flag BOOLEAN NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE INDEX IF NOT EXISTS idx_clips_player_id ON clips(player_id);
    """
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
        conn.commit()


# WHAT: Create a player by name, or return the existing row if that name already exists.
# WHY:  Allows uploading multiple batches of clips for "Harry Kane" without duplicate rows.
def get_or_create_player(name: str) -> Dict[str, Any]:
    clean_name = name.strip()
    sql = """
    INSERT INTO players (name)
    VALUES (%s)
    ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
    RETURNING id, name, created_at;
    """
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (clean_name,))
            row = cur.fetchone()
        conn.commit()
    return dict(row)


# WHAT: List all players along with how many penalty clips have been analyzed for each.
# WHY:  Powers the home page roster table.
def list_players() -> List[Dict[str, Any]]:
    sql = """
    SELECT p.id, p.name, p.created_at, COUNT(c.id)::INT AS clip_count
    FROM players p
    LEFT JOIN clips c ON c.player_id = p.id
    GROUP BY p.id
    ORDER BY p.created_at DESC;
    """
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return [dict(r) for r in cur.fetchall()]


# WHAT: Fetch one player by ID (returns None if not found).
# WHY:  Used by FastAPI to return a clean 404 when a user requests a non-existent player.
def get_player(player_id: int) -> Optional[Dict[str, Any]]:
    sql = "SELECT id, name, created_at FROM players WHERE id = %s;"
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (player_id,))
            row = cur.fetchone()
            return dict(row) if row else None


# WHAT: Save one analyzed penalty clip and its 5 biomechanical metrics to PostgreSQL.
# WHY:  Persists the CV/Math output so we never have to re-run YOLO on the same clip.
def insert_clip(
    player_id: int,
    goal_zone: str,
    raw_video_path: str,
    annotated_video_path: str,
    strike_frame_idx: int,
    torso_lean_deg: float,
    hip_angle_deg: float,
    approach_angle_deg: float,
    velocity_drop_pct: float,
    stutter_flag: bool,
) -> Dict[str, Any]:
    sql = """
    INSERT INTO clips (
        player_id, goal_zone, raw_video_path, annotated_video_path,
        strike_frame_idx, torso_lean_deg, hip_angle_deg,
        approach_angle_deg, velocity_drop_pct, stutter_flag
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *;
    """
    params = (
        player_id,
        goal_zone,
        raw_video_path,
        annotated_video_path,
        strike_frame_idx,
        torso_lean_deg,
        hip_angle_deg,
        approach_angle_deg,
        velocity_drop_pct,
        stutter_flag,
    )
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        conn.commit()
    return dict(row)


# WHAT: Fetch all analyzed clips for one player, oldest-to-newest.
# WHY:  Provides the feature rows needed by pattern_miner.py and the video replay list.
def get_clips_for_player(player_id: int) -> List[Dict[str, Any]]:
    sql = """
    SELECT *
    FROM clips
    WHERE player_id = %s
    ORDER BY created_at ASC, id ASC;
    """
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (player_id,))
            return [dict(r) for r in cur.fetchall()]


# WHAT: Fetch a single clip record by its ID.
# WHY:  Used by the video streaming endpoint to look up the annotated_video_path on disk.
def get_clip(clip_id: int) -> Optional[Dict[str, Any]]:
    sql = "SELECT * FROM clips WHERE id = %s;"
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (clip_id,))
            row = cur.fetchone()
            return dict(row) if row else None

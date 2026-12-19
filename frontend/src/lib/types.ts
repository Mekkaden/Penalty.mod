export type GoalZone =
  | "Top-Left"
  | "Top-Center"
  | "Top-Right"
  | "Bottom-Left"
  | "Bottom-Center"
  | "Bottom-Right";

export const GOAL_ZONES: GoalZone[] = [
  "Top-Left",
  "Top-Center",
  "Top-Right",
  "Bottom-Left",
  "Bottom-Center",
  "Bottom-Right",
];

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface PlayerSummary {
  id: number;
  name: string;
  created_at: string;
  clip_count: number;
}

export interface TellRule {
  rule_text: string;
  predicted_zone: string;
  confidence_pct: number;
  clip_count: number;
}

export interface AnalyzedClip {
  id: number;
  goal_zone: GoalZone;
  strike_frame_idx: number;
  torso_lean_deg: number;
  hip_angle_deg: number;
  approach_angle_deg: number;
  velocity_drop_pct: number;
  stutter_flag: boolean;
  video_url: string;
  created_at: string;
}

export interface PlayerDossier {
  player: {
    id: number;
    name: string;
    created_at: string;
  };
  total_clips: number;
  strategy: string;
  stutter_rate_pct: number;
  zone_counts: Record<GoalZone, number>;
  rules: TellRule[];
  clips: AnalyzedClip[];
}

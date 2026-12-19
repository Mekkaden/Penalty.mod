"use client";

import { useState } from "react";
import { Play } from "lucide-react";
import { AnalyzedClip, API_BASE_URL } from "@/lib/types";

interface SkeletonPlayerProps {
  clips: AnalyzedClip[];
}

export default function SkeletonPlayer({ clips }: SkeletonPlayerProps) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const activeClip = clips[selectedIdx];

  if (!activeClip) {
    return null;
  }

  return (
    <section className="rounded-lg border border-[#1F1F1F] bg-[#0A0A0A] p-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-white">
            Annotated Skeleton Replay
          </h2>
          <p className="text-xs text-neutral-400">
            17-point COCO pose overlay with peak-velocity strike frame detection
          </p>
        </div>
        <span className="rounded border border-[#1F1F1F] bg-black px-2.5 py-1 font-mono text-xs text-[#A3E635]">
          {activeClip.goal_zone}
        </span>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Video Player */}
        <div className="lg:col-span-2">
          <div className="overflow-hidden rounded border border-[#1F1F1F] bg-black">
            <video
              key={activeClip.id}
              controls
              playsInline
              className="aspect-video w-full bg-black"
              src={`${API_BASE_URL}${activeClip.video_url}`}
            />
          </div>

          {/* Biomechanical Metrics Strip */}
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
            <MetricBox
              label="Torso Lean"
              value={`${activeClip.torso_lean_deg.toFixed(1)}°`}
            />
            <MetricBox
              label="Hip Angle"
              value={`${activeClip.hip_angle_deg.toFixed(1)}°`}
            />
            <MetricBox
              label="Approach"
              value={`${activeClip.approach_angle_deg.toFixed(1)}°`}
            />
            <MetricBox
              label="Speed Drop"
              value={`${activeClip.velocity_drop_pct.toFixed(0)}%`}
              highlight={activeClip.stutter_flag}
            />
          </div>
        </div>

        {/* Clip Selector List */}
        <div className="space-y-2">
          <p className="font-mono text-xs uppercase text-neutral-500">
            Clips ({clips.length})
          </p>
          <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
            {clips.map((clip, idx) => {
              const isSelected = idx === selectedIdx;
              return (
                <button
                  key={clip.id}
                  type="button"
                  onClick={() => setSelectedIdx(idx)}
                  className={`flex w-full items-center justify-between rounded border px-3 py-2.5 text-left transition ${
                    isSelected
                      ? "border-[#22D3EE] bg-[#22D3EE]/10"
                      : "border-[#1F1F1F] bg-black hover:border-neutral-700"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <Play
                      className={`h-3.5 w-3.5 ${
                        isSelected ? "text-[#22D3EE]" : "text-neutral-500"
                      }`}
                    />
                    <div>
                      <div className="font-mono text-xs text-white">
                        Clip #{idx + 1} · {clip.goal_zone}
                      </div>
                      <div className="font-mono text-[10px] text-neutral-500">
                        Strike @ frame {clip.strike_frame_idx}
                      </div>
                    </div>
                  </div>
                  {clip.stutter_flag && (
                    <span className="rounded border border-[#22D3EE]/40 px-1.5 py-0.5 font-mono text-[10px] text-[#22D3EE]">
                      STUTTER
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

function MetricBox({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) {
  return (
    <div className="rounded border border-[#1F1F1F] bg-black p-3">
      <div className="font-mono text-[10px] uppercase text-neutral-500">
        {label}
      </div>
      <div
        className={`mt-1 font-mono text-base font-semibold ${
          highlight ? "text-[#22D3EE]" : "text-white"
        }`}
      >
        {value}
      </div>
    </div>
  );
}

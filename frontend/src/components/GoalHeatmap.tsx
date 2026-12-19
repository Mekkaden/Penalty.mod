"use client";

import { GOAL_ZONES, GoalZone } from "@/lib/types";

interface GoalHeatmapProps {
  zoneCounts: Record<GoalZone, number>;
  totalClips: number;
}

export default function GoalHeatmap({ zoneCounts, totalClips }: GoalHeatmapProps) {
  const maxCount = Math.max(1, ...Object.values(zoneCounts));

  return (
    <section className="rounded-lg border border-[#1F1F1F] bg-[#0A0A0A] p-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-white">
            3×2 Goal-Zone Heatmap
          </h2>
          <p className="text-xs text-neutral-400">
            Goalkeeper&apos;s view — shot placement across {totalClips} clip
            {totalClips === 1 ? "" : "s"}
          </p>
        </div>
        <span className="font-mono text-xs text-[#22D3EE]">
          {totalClips} SHOTS
        </span>
      </div>

      {/* Goalpost Frame */}
      <div className="rounded-t-md border-x-2 border-t-2 border-neutral-600 bg-black p-2">
        <div className="grid grid-cols-3 gap-2">
          {GOAL_ZONES.map((zone) => {
            const count = zoneCounts[zone] || 0;
            const pct = totalClips > 0 ? Math.round((count / totalClips) * 100) : 0;
            const intensity = count / maxCount;

            return (
              <div
                key={zone}
                className="flex flex-col items-center justify-center rounded border border-[#1F1F1F] py-6 transition"
                style={{
                  backgroundColor:
                    count > 0
                      ? `rgba(163, 230, 53, ${0.1 + intensity * 0.35})`
                      : "#0A0A0A",
                  borderColor: count > 0 ? "#A3E635" : "#1F1F1F",
                }}
              >
                <span className="font-mono text-[11px] uppercase text-neutral-400">
                  {zone}
                </span>
                <span className="mt-1 font-mono text-2xl font-bold text-white">
                  {pct}%
                </span>
                <span className="font-mono text-[11px] text-neutral-400">
                  {count} {count === 1 ? "clip" : "clips"}
                </span>
              </div>
            );
          })}
        </div>
      </div>
      <div className="h-1.5 w-full bg-neutral-800" />
    </section>
  );
}

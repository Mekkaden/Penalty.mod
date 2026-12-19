"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Plus } from "lucide-react";
import ClipUploader from "@/components/ClipUploader";
import GoalHeatmap from "@/components/GoalHeatmap";
import SkeletonPlayer from "@/components/SkeletonPlayer";
import TellRulesCard from "@/components/TellRulesCard";
import { API_BASE_URL, PlayerDossier } from "@/lib/types";

export default function PlayerDossierPage() {
  const params = useParams<{ id: string }>();
  const playerId = params?.id;

  const [dossier, setDossier] = useState<PlayerDossier | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showUploader, setShowUploader] = useState(false);

  const loadDossier = useCallback(async () => {
    if (!playerId) return;
    try {
      setError(null);
      const res = await fetch(`${API_BASE_URL}/players/${playerId}/dossier`, {
        cache: "no-store",
      });
      if (!res.ok) {
        throw new Error(
          res.status === 404 ? "Player not found." : `API error (${res.status})`
        );
      }
      const data: PlayerDossier = await res.json();
      setDossier(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dossier");
    } finally {
      setLoading(false);
    }
  }, [playerId]);

  useEffect(() => {
    loadDossier();
  }, [loadDossier]);

  if (loading) {
    return (
      <div className="py-12 font-mono text-xs text-neutral-400">
        Loading scouting dossier...
      </div>
    );
  }

  if (error || !dossier) {
    return (
      <div className="space-y-4">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 font-mono text-xs text-neutral-400 hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Roster
        </Link>
        <div className="rounded border border-red-900/60 bg-red-950/20 p-4 font-mono text-xs text-red-400">
          {error || "Dossier unavailable."}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#1F1F1F] pb-5">
        <div>
          <Link
            href="/"
            className="mb-2 inline-flex items-center gap-1.5 font-mono text-xs text-neutral-400 hover:text-[#22D3EE]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Players
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            {dossier.player.name}
          </h1>
          <p className="mt-1 font-mono text-xs text-neutral-400">
            GOALKEEPER SCOUTING DOSSIER · {dossier.total_clips} ANALYZED CLIPS
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowUploader((v) => !v)}
          className="inline-flex items-center gap-2 rounded border border-[#1F1F1F] bg-[#0A0A0A] px-3.5 py-2 font-mono text-xs text-[#A3E635] transition hover:border-[#A3E635]"
        >
          <Plus className="h-3.5 w-3.5" />
          {showUploader ? "Hide Uploader" : "Add More Clips"}
        </button>
      </div>

      {showUploader && (
        <ClipUploader
          defaultPlayerName={dossier.player.name}
          onUploadComplete={() => {
            loadDossier();
          }}
        />
      )}

      {/* 1-Page Scouting Grid: Heatmap + Tell Rules */}
      <div className="grid gap-6 lg:grid-cols-2">
        <GoalHeatmap
          zoneCounts={dossier.zone_counts}
          totalClips={dossier.total_clips}
        />
        <TellRulesCard
          strategy={dossier.strategy}
          stutterRatePct={dossier.stutter_rate_pct}
          rules={dossier.rules}
        />
      </div>

      {/* Annotated Skeleton Video Replay */}
      <SkeletonPlayer clips={dossier.clips} />
    </div>
  );
}

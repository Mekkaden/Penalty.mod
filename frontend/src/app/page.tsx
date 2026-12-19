"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Users } from "lucide-react";
import ClipUploader from "@/components/ClipUploader";
import { API_BASE_URL, PlayerSummary } from "@/lib/types";

export default function HomePage() {
  const [players, setPlayers] = useState<PlayerSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);

  const fetchPlayers = useCallback(async () => {
    try {
      setApiError(null);
      const res = await fetch(`${API_BASE_URL}/players`, { cache: "no-store" });
      if (!res.ok) throw new Error(`API returned ${res.status}`);
      const data: PlayerSummary[] = await res.json();
      setPlayers(data);
    } catch {
      setApiError("Backend offline — start FastAPI on localhost:8000.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPlayers();
  }, [fetchPlayers]);

  return (
    <div className="space-y-8">
      {/* Hero Header */}
      <div className="border-b border-[#1F1F1F] pb-6">
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Goalkeeper Scouting Terminal
        </h1>
        <p className="mt-1.5 text-sm text-neutral-400">
          Upload penalty kick clips, extract 17-point pose kinematics, and mine
          interpretable <span className="font-mono text-[#A3E635]">IF → THEN</span>{" "}
          tells for matchday preparation.
        </p>
      </div>

      {/* Multi-Clip Uploader */}
      <ClipUploader onUploadComplete={() => fetchPlayers()} />

      {/* Scouted Player Roster */}
      <section className="rounded-lg border border-[#1F1F1F] bg-[#0A0A0A] p-6">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-[#22D3EE]" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-white">
              Scouted Strikers
            </h2>
          </div>
          <span className="font-mono text-xs text-neutral-500">
            {players.length} PLAYERS
          </span>
        </div>

        {loading ? (
          <p className="font-mono text-xs text-neutral-500">Loading roster...</p>
        ) : apiError ? (
          <p className="rounded border border-red-900/60 bg-red-950/20 p-3 font-mono text-xs text-red-400">
            {apiError}
          </p>
        ) : players.length === 0 ? (
          <p className="rounded border border-[#1F1F1F] bg-black p-4 font-mono text-xs text-neutral-500">
            No players scouted yet. Upload clips above to generate your first dossier.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {players.map((player) => (
              <Link
                key={player.id}
                href={`/player/${player.id}`}
                className="group flex items-center justify-between rounded border border-[#1F1F1F] bg-black p-4 transition hover:border-[#A3E635]"
              >
                <div>
                  <div className="font-semibold text-white group-hover:text-[#A3E635]">
                    {player.name}
                  </div>
                  <div className="mt-1 font-mono text-xs text-neutral-400">
                    {player.clip_count}{" "}
                    {player.clip_count === 1 ? "clip" : "clips"} analyzed
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 text-neutral-600 transition group-hover:translate-x-0.5 group-hover:text-[#A3E635]" />
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

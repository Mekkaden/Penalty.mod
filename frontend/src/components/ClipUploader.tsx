"use client";

import { useState } from "react";
import { Upload, CheckCircle2, Loader2, AlertCircle, Target } from "lucide-react";
import { API_BASE_URL, GOAL_ZONES, GoalZone } from "@/lib/types";

interface QueuedClip {
  file: File;
  zone: GoalZone;
  status: "pending" | "uploading" | "done" | "error";
  errorMsg?: string;
}

interface ClipUploaderProps {
  defaultPlayerName?: string;
  onUploadComplete?: (playerId: number) => void;
}

export default function ClipUploader({
  defaultPlayerName = "",
  onUploadComplete,
}: ClipUploaderProps) {
  const [playerName, setPlayerName] = useState(defaultPlayerName);
  const [queue, setQueue] = useState<QueuedClip[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [lastPlayerId, setLastPlayerId] = useState<number | null>(null);

  const handleFilesSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).filter((f) =>
      f.name.toLowerCase().endsWith(".mp4")
    );
    if (!files.length) return;

    const newItems: QueuedClip[] = files.map((file) => ({
      file,
      zone: "Bottom-Left",
      status: "pending",
    }));
    setQueue((prev) => [...prev, ...newItems]);
    e.target.value = "";
  };

  const setClipZone = (index: number, zone: GoalZone) => {
    setQueue((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, zone } : item))
    );
  };

  const removeClip = (index: number) => {
    setQueue((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleAnalyzeAll = async () => {
    if (!playerName.trim() || queue.length === 0 || isRunning) return;
    setIsRunning(true);
    let resolvedPlayerId: number | null = null;

    for (let i = 0; i < queue.length; i++) {
      if (queue[i].status === "done") continue;

      setQueue((prev) =>
        prev.map((item, idx) =>
          idx === i ? { ...item, status: "uploading", errorMsg: undefined } : item
        )
      );

      try {
        const formData = new FormData();
        formData.append("player_name", playerName.trim());
        formData.append("goal_zone", queue[i].zone);
        formData.append("file", queue[i].file);

        const res = await fetch(`${API_BASE_URL}/clips/analyze`, {
          method: "POST",
          body: formData,
        });

        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${res.status}`);
        }

        const data = await res.json();
        resolvedPlayerId = data.player.id;
        setLastPlayerId(resolvedPlayerId);

        setQueue((prev) =>
          prev.map((item, idx) => (idx === i ? { ...item, status: "done" } : item))
        );
      } catch (err) {
        const message = err instanceof Error ? err.message : "Upload failed";
        setQueue((prev) =>
          prev.map((item, idx) =>
            idx === i ? { ...item, status: "error", errorMsg: message } : item
          )
        );
      }
    }

    setIsRunning(false);
    if (resolvedPlayerId && onUploadComplete) {
      onUploadComplete(resolvedPlayerId);
    }
  };

  const pendingCount = queue.filter((q) => q.status !== "done").length;

  return (
    <section className="rounded-lg border border-[#1F1F1F] bg-[#0A0A0A] p-6">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">
            Ingest Penalty Clips
          </h2>
          <p className="text-xs text-neutral-400">
            Upload 5–10 short .mp4 clips and tag each shot on the 6-zone goal grid.
          </p>
        </div>
        <Target className="h-5 w-5 text-[#A3E635]" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1.5 block font-mono text-xs uppercase text-neutral-400">
            Striker Name
          </label>
          <input
            type="text"
            value={playerName}
            onChange={(e) => setPlayerName(e.target.value)}
            placeholder="e.g. Harry Kane"
            disabled={isRunning}
            className="w-full rounded border border-[#1F1F1F] bg-black px-3 py-2 text-sm text-white placeholder-neutral-600 focus:border-[#22D3EE] focus:outline-none"
          />
        </div>

        <div>
          <label className="mb-1.5 block font-mono text-xs uppercase text-neutral-400">
            Select .MP4 Clips
          </label>
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded border border-dashed border-neutral-700 bg-black px-3 py-2 text-sm text-neutral-300 transition hover:border-[#A3E635] hover:text-[#A3E635]">
            <Upload className="h-4 w-4" />
            <span>Add MP4 Files</span>
            <input
              type="file"
              accept=".mp4,video/mp4"
              multiple
              onChange={handleFilesSelected}
              disabled={isRunning}
              className="hidden"
            />
          </label>
        </div>
      </div>

      {queue.length > 0 && (
        <div className="mt-6 space-y-3">
          {queue.map((item, idx) => (
            <div
              key={`${item.file.name}-${idx}`}
              className="flex flex-col justify-between gap-4 rounded border border-[#1F1F1F] bg-black p-4 sm:flex-row sm:items-center"
            >
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  {item.status === "uploading" && (
                    <Loader2 className="h-4 w-4 animate-spin text-[#22D3EE]" />
                  )}
                  {item.status === "done" && (
                    <CheckCircle2 className="h-4 w-4 text-[#A3E635]" />
                  )}
                  {item.status === "error" && (
                    <AlertCircle className="h-4 w-4 text-red-400" />
                  )}
                  <span className="truncate font-mono text-sm text-white">
                    {item.file.name}
                  </span>
                </div>
                {item.errorMsg && (
                  <p className="mt-1 text-xs text-red-400">{item.errorMsg}</p>
                )}
              </div>

              {/* 1-Click 6-Zone Goal Grid Tagger */}
              <div className="grid grid-cols-3 gap-1">
                {GOAL_ZONES.map((zone) => {
                  const selected = item.zone === zone;
                  return (
                    <button
                      key={zone}
                      type="button"
                      disabled={isRunning || item.status === "done"}
                      onClick={() => setClipZone(idx, zone)}
                      className={`rounded border px-2 py-1 font-mono text-[10px] transition ${
                        selected
                          ? "border-[#A3E635] bg-[#A3E635]/15 text-[#A3E635]"
                          : "border-[#1F1F1F] bg-[#0A0A0A] text-neutral-400 hover:border-neutral-600"
                      }`}
                    >
                      {zone}
                    </button>
                  );
                })}
              </div>

              {!isRunning && item.status !== "done" && (
                <button
                  type="button"
                  onClick={() => removeClip(idx)}
                  className="font-mono text-xs text-neutral-500 hover:text-red-400"
                >
                  Remove
                </button>
              )}
            </div>
          ))}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              type="button"
              disabled={!playerName.trim() || pendingCount === 0 || isRunning}
              onClick={handleAnalyzeAll}
              className="inline-flex items-center gap-2 rounded bg-[#A3E635] px-4 py-2 font-mono text-xs font-semibold uppercase tracking-wide text-black transition hover:bg-[#bef264] disabled:cursor-not-allowed disabled:opacity-40"
            >
              {isRunning ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running YOLO + Kinematics...
                </>
              ) : (
                `Analyze ${pendingCount} Clip${pendingCount === 1 ? "" : "s"}`
              )}
            </button>

            {lastPlayerId && !isRunning && (
              <a
                href={`/player/${lastPlayerId}`}
                className="font-mono text-xs text-[#22D3EE] underline underline-offset-4 hover:text-white"
              >
                Open Scouting Dossier →
              </a>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

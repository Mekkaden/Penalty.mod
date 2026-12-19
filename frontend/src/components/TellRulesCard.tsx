"use client";

import { Cpu, Zap } from "lucide-react";
import { TellRule } from "@/lib/types";

interface TellRulesCardProps {
  strategy: string;
  stutterRatePct: number;
  rules: TellRule[];
}

export default function TellRulesCard({
  strategy,
  stutterRatePct,
  rules,
}: TellRulesCardProps) {
  const isKeeperDependent = strategy === "Keeper-Dependent";

  return (
    <section className="rounded-lg border border-[#1F1F1F] bg-[#0A0A0A] p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-white">
            Strategy &amp; Automated &ldquo;Tell&rdquo; Rules
          </h2>
          <p className="text-xs text-neutral-400">
            Mined via shallow Decision Tree across biomechanical strike features
          </p>
        </div>

        <div
          className={`inline-flex items-center gap-2 rounded border px-3 py-1.5 font-mono text-xs font-semibold ${
            isKeeperDependent
              ? "border-[#22D3EE] bg-[#22D3EE]/10 text-[#22D3EE]"
              : "border-[#A3E635] bg-[#A3E635]/10 text-[#A3E635]"
          }`}
        >
          {isKeeperDependent ? (
            <Cpu className="h-3.5 w-3.5" />
          ) : (
            <Zap className="h-3.5 w-3.5" />
          )}
          <span>{strategy}</span>
          <span className="text-neutral-400">({stutterRatePct}% stutter)</span>
        </div>
      </div>

      {rules.length === 0 ? (
        <p className="rounded border border-[#1F1F1F] bg-black p-4 font-mono text-xs text-neutral-500">
          No clips analyzed yet for this player.
        </p>
      ) : (
        <div className="space-y-2.5">
          {rules.map((rule, idx) => (
            <div
              key={idx}
              className="flex flex-col justify-between gap-2 rounded border border-[#1F1F1F] bg-black p-4 sm:flex-row sm:items-center"
            >
              <p className="font-mono text-xs leading-relaxed text-neutral-100">
                {rule.rule_text}
              </p>
              <span className="shrink-0 self-start rounded border border-[#A3E635]/40 bg-[#A3E635]/10 px-2.5 py-1 font-mono text-[11px] font-semibold text-[#A3E635] sm:self-center">
                {rule.predicted_zone} · {rule.confidence_pct.toFixed(0)}%
              </span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

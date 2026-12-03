"use client";

import { useLayoutEffect, useRef } from "react";

import { ChartIcon } from "@/components/icons/chart-icon";
import { FileIcon } from "@/components/icons/file-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { usePolled } from "@/components/steam/steam-client";
import { Meter } from "@/components/ui/meter";
import { Panel, PanelEmpty } from "@/components/ui/panel";
import type { SteamCacheStats, SteamCacheWindow, SteamPrefillLog } from "@/lib/api";
import { formatBytes } from "@/lib/format";

const STATS_POLL_MS = 60_000;
const LOG_POLL_MS = 30_000;
const LOG_RUNNING_POLL_MS = 3_000;
const LOG_LINES = 300;

function HitWindow({ label, window }: { label: string; window: SteamCacheWindow }) {
  const total = window.hit_bytes + window.miss_bytes;
  const ratio = total ? (window.hit_bytes / total) * 100 : 0;
  return (
    <div className="glass flex flex-col gap-2 rounded-2xl px-4 py-3">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-xs text-muted">{label}</span>
        <span className="text-2xl font-semibold tracking-tight text-foreground tabular-nums">
          {total ? `${ratio.toFixed(0)}%` : "—"}
        </span>
      </div>
      <Meter percent={ratio} barClassName="bg-emerald-500" />
      <p className="text-xs text-muted tabular-nums">
        {formatBytes(window.hit_bytes)} from the cache · {formatBytes(window.miss_bytes)} from the internet
      </p>
      {window.prefill_bytes > 0 && (
        <p className="text-xs text-muted tabular-nums">{formatBytes(window.prefill_bytes)} downloaded by the prefill</p>
      )}
    </div>
  );
}

/** How much of what the PCs downloaded came from the cache instead of the internet. */
export function HitsPanel() {
  const { data, error } = usePolled<SteamCacheStats>("cache/stats", STATS_POLL_MS);
  return (
    <Panel id="steam-hits" title="Cache hits" subtitle="Share of what the PCs downloaded that came from the server" Icon={ChartIcon} accent="amber">
      {error && !data && <Callout tone="red">{error}</Callout>}
      {!data && !error && (
        <p className="flex items-center gap-2 text-sm text-muted">
          <Spinner className="h-3.5 w-3.5 text-amber-500" /> Reading the cache log…
        </p>
      )}
      {data && !data.log_found && <PanelEmpty height={120}>No downloads through the cache yet.</PanelEmpty>}
      {data && data.log_found && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <HitWindow label="Last 24 hours" window={data.last_24h} />
          <HitWindow label="Last 7 days" window={data.last_7d} />
        </div>
      )}
    </Panel>
  );
}

/** The latest prefill's output, followed closely while it runs. */
export function PrefillLogPanel({ running }: { running: boolean }) {
  const { data, error } = usePolled<SteamPrefillLog>(
    `prefill/log?lines=${LOG_LINES}`,
    running ? LOG_RUNNING_POLL_MS : LOG_POLL_MS,
    running,
  );
  const box = useRef<HTMLDivElement>(null);

  // Follows the end of the log, unless it was scrolled up to read something
  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    if (element.scrollHeight - element.scrollTop - element.clientHeight < 80) element.scrollTop = element.scrollHeight;
  }, [data]);

  return (
    <Panel id="steam-log" title="Download log" subtitle={data?.file ?? "Latest download"} Icon={FileIcon} accent="sky">
      {error && <Callout tone="amber">{error}</Callout>}
      <div className="overflow-hidden rounded-2xl border border-white/10 bg-zinc-950/90 shadow-inner">
        <div className="flex items-center justify-between gap-3 border-b border-white/8 px-4 py-2 text-xs text-zinc-400">
          <span className="inline-flex items-center gap-2 font-medium tracking-wide">
            {running && <span aria-hidden className="pulse-dot h-1.5 w-1.5 text-emerald-500" />}
            {data?.file ?? "prefill"}
          </span>
          <span className="tabular-nums">{data ? `last ${data.lines.length} of ${data.total_lines} lines` : ""}</span>
        </div>
        <div ref={box} className="h-96 overflow-auto px-4 py-3 font-mono text-xs leading-5">
          {!data ? (
            <p className="flex items-center gap-2 text-zinc-500">
              <Spinner className="h-3 w-3" />
              reading the log…
            </p>
          ) : data.file === null ? (
            <p className="text-zinc-500">The prefill has not run yet.</p>
          ) : (
            data.lines.map((line, index) => (
              <p key={index} className="whitespace-pre-wrap break-all text-zinc-300">
                {line}
              </p>
            ))
          )}
        </div>
      </div>
    </Panel>
  );
}

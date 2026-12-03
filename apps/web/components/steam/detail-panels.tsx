"use client";

import { useLayoutEffect, useRef, useState } from "react";

import { ChartIcon } from "@/components/icons/chart-icon";
import { FileIcon } from "@/components/icons/file-icon";
import { GamepadIcon } from "@/components/icons/gamepad-icon";
import { RefreshIcon } from "@/components/icons/refresh-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { usePolled } from "@/components/steam/steam-client";
import { Meter } from "@/components/ui/meter";
import { Panel, PanelEmpty } from "@/components/ui/panel";
import type { SteamApps, SteamCacheStats, SteamCacheWindow, SteamPrefillLog } from "@/lib/api";
import { formatBytes, formatSince } from "@/lib/format";

// Asking Steam for the games' sizes is slow; the agent keeps the answer 10 minutes
const APPS_POLL_MS = 10 * 60_000;
const STATS_POLL_MS = 60_000;
const LOG_POLL_MS = 30_000;
const LOG_RUNNING_POLL_MS = 3_000;
const LOG_LINES = 300;

/** The games the nightly download keeps up to date, with their download size. */
export function AppsPanel() {
  const [fresh, setFresh] = useState(0);
  const { data, error, status } = usePolled<SteamApps>(fresh ? "apps?fresh=true" : "apps", APPS_POLL_MS, fresh);
  const loading = !data && !error;

  return (
    <Panel
      id="steam-apps"
      title="Chosen games"
      subtitle={data ? `${data.apps.length} games · ${formatBytes(data.total_bytes)} to download` : "Asking Steam…"}
      Icon={GamepadIcon}
      accent="emerald"
      actions={
        <button
          type="button"
          onClick={() => setFresh((value) => value + 1)}
          disabled={loading}
          aria-label="Ask Steam again"
          className="glass inline-flex h-8 w-8 items-center justify-center rounded-xl text-muted transition hover:text-foreground disabled:opacity-40"
        >
          <RefreshIcon className="h-4 w-4" />
        </button>
      }
    >
      {loading && (
        <p className="flex items-center gap-2 text-sm text-muted">
          <Spinner className="h-3.5 w-3.5 text-emerald-500" /> Asking Steam for the sizes, this takes a minute…
        </p>
      )}
      {error && (status === 409 ? <PanelEmpty height={120}>{error}</PanelEmpty> : <Callout tone="red">{error}</Callout>)}
      {data && data.apps.length === 0 && (
        <PanelEmpty height={120}>No games chosen yet. Choose them with select-apps on the server.</PanelEmpty>
      )}
      {data && data.apps.length > 0 && (
        <ul className="flex flex-col divide-y divide-surface-border">
          {[...data.apps]
            .sort((a, b) => b.bytes - a.bytes)
            .map((app) => (
              <li key={app.name} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span className="min-w-0 truncate text-foreground">{app.name}</span>
                <span className="shrink-0 text-muted tabular-nums">{formatBytes(app.bytes)}</span>
              </li>
            ))}
        </ul>
      )}
      {data?.checked_at && <p className="mt-3 text-xs text-muted">Checked {formatSince(data.checked_at)}</p>}
    </Panel>
  );
}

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
    </div>
  );
}

/** How much of what the PCs downloaded came from the cache instead of the internet. */
export function HitsPanel() {
  const { data, error } = usePolled<SteamCacheStats>("cache/stats", STATS_POLL_MS);
  return (
    <Panel id="steam-hits" title="Cache hits" subtitle="Share of Steam downloads served from the server" Icon={ChartIcon} accent="amber">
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
    <Panel id="steam-log" title="Download log" subtitle={data?.file ?? "Latest nightly download"} Icon={FileIcon} accent="sky">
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

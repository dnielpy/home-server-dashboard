"use client";

import { useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { ClockIcon } from "@/components/icons/clock-icon";
import { DiskIcon } from "@/components/icons/disk-icon";
import { DownloadIcon } from "@/components/icons/download-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { callSteam, errorMessage, usePolled } from "@/components/steam/steam-client";
import { Meter } from "@/components/ui/meter";
import { Panel, PanelSkeleton } from "@/components/ui/panel";
import { Reveal } from "@/components/ui/reveal";
import type { SteamStatus } from "@/lib/api";
import { formatBytes, formatElapsed, formatSince } from "@/lib/format";

const POLL_MS = 15_000;
// While the prefill runs, its state and log change quickly
const RUNNING_POLL_MS = 4_000;

/** Lancache counts its limit in powers of 1024 (CACHE_DISK_SIZE=500g), so the cache and its limit read as 500 GB. */
function formatCacheBytes(bytes: number): string {
  return formatBytes((bytes / 1024 ** 3) * 1000 ** 3);
}

function percent(part: number, whole: number | null | undefined): number {
  return whole ? (part / whole) * 100 : 0;
}

/** The cache's size against its limit, and what is left on the external disk. */
function SpacePanel({ status }: { status: SteamStatus }) {
  const used = status.cache_bytes;
  const limit = status.limit_bytes;
  const disk = status.disk;
  return (
    <Panel
      id="steam-space"
      title="Space"
      subtitle={limit ? `Cache limit ${formatCacheBytes(limit)}` : "Cache on the external disk"}
      Icon={DiskIcon}
      accent="sky"
    >
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-2">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm text-muted">Cache</span>
            <span className="text-sm text-foreground tabular-nums">
              {used === null ? (
                <span className="inline-flex items-center gap-2 text-muted">
                  <Spinner className="h-3 w-3 text-sky-500" /> measuring…
                </span>
              ) : (
                <>
                  <span className="text-2xl font-semibold tracking-tight">{formatCacheBytes(used)}</span>
                  {limit ? <span className="text-muted"> / {formatCacheBytes(limit)}</span> : null}
                </>
              )}
            </span>
          </div>
          <Meter percent={used === null ? 0 : percent(used, limit)} active={status.measuring} className="h-2" />
        </div>
        {disk && (
          <div className="flex flex-col gap-2">
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="text-muted">External disk</span>
              <span className="text-foreground tabular-nums">
                {formatBytes(disk.free)} free <span className="text-muted">of {formatBytes(disk.total)}</span>
              </span>
            </div>
            <Meter
              percent={percent(disk.used, disk.total)}
              barClassName={percent(disk.used, disk.total) > 90 ? "bg-red-500" : undefined}
              className="h-1.5"
            />
            {status.min_free_bytes ? (
              <p className="text-xs text-muted">
                The cache removes its oldest games when the disk has less than {formatCacheBytes(status.min_free_bytes)} free.
              </p>
            ) : null}
          </div>
        )}
      </div>
    </Panel>
  );
}

function lastRunBadge(status: SteamStatus) {
  const { running, last } = status.prefill;
  if (running) {
    return (
      <Badge tone="sky" live>
        Downloading
      </Badge>
    );
  }
  if (!last) return <Badge tone="zinc">Never ran</Badge>;
  if (last.exit_code === 0) return <Badge tone="green">✓ OK</Badge>;
  if (last.exit_code === null) return <Badge tone="amber">Interrupted</Badge>;
  return <Badge tone="red">✗ Failed ({last.exit_code})</Badge>;
}

/** The nightly prefill: its last run, the next one and a button to run it now. */
function PrefillPanel({ status, onStarted }: { status: SteamStatus; onStarted: () => void }) {
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { last, next_run: nextRun, running, timer, logged_in: loggedIn } = status.prefill;
  const duration =
    last?.finished_at && last.started_at
      ? formatElapsed(new Date(last.finished_at).getTime() - new Date(last.started_at).getTime())
      : null;

  async function start() {
    setStarting(true);
    setError(null);
    try {
      await callSteam("prefill/run", "POST");
      onStarted();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setStarting(false);
    }
  }

  return (
    <Panel
      id="steam-prefill"
      title="Nightly download"
      subtitle="Downloads the chosen games through the cache"
      Icon={ClockIcon}
      accent="violet"
      actions={
        <button
          type="button"
          onClick={start}
          disabled={!loggedIn || running || starting}
          className="inline-flex items-center gap-2 rounded-xl bg-linear-to-b from-emerald-400 to-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-[0_8px_24px_-8px_rgb(16_185_129/0.8)] transition hover:brightness-110 disabled:pointer-events-none disabled:opacity-40"
        >
          {starting || running ? <Spinner className="h-3.5 w-3.5" /> : <DownloadIcon className="h-4 w-4" />}
          {running ? "Downloading…" : "Download now"}
        </button>
      }
    >
      <div className="flex flex-col gap-4">
        {error && <Callout tone="red">{error}</Callout>}
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="glass rounded-2xl px-4 py-3">
            <dt className="text-xs text-muted">Last run</dt>
            <dd className="mt-1 flex flex-wrap items-center gap-2 text-sm text-foreground tabular-nums">
              {last ? formatSince(last.started_at) : "—"} {lastRunBadge(status)}
            </dd>
          </div>
          <div className="glass rounded-2xl px-4 py-3">
            <dt className="text-xs text-muted">Duration</dt>
            <dd className="mt-1 text-sm text-foreground tabular-nums">
              {running ? "running…" : (duration ?? "—")}
            </dd>
          </div>
          <div className="glass rounded-2xl px-4 py-3">
            <dt className="text-xs text-muted">Next run</dt>
            <dd className="mt-1 text-sm text-foreground tabular-nums">
              {nextRun ? formatSince(nextRun) : timer ? "—" : <Badge tone="amber">Timer off</Badge>}
            </dd>
          </div>
        </dl>
      </div>
    </Panel>
  );
}

/** What to do on the server before the prefill can run. */
function LoginNotice({ status }: { status: SteamStatus }) {
  const { logged_in: loggedIn, has_selection: hasSelection } = status.prefill;
  if (loggedIn && hasSelection) return null;
  return (
    <div className="glass rounded-3xl p-5 xl:p-6">
      <h2 className="font-semibold tracking-tight text-foreground">
        {loggedIn ? "Choose the games to download" : "Log in to Steam on the server"}
      </h2>
      <p className="mt-1 text-sm text-muted">
        {loggedIn
          ? "No games are chosen yet, so the nightly download has nothing to do."
          : "The nightly download needs a Steam account. Log in once from a terminal on the server; it asks for the user, the password and the Steam Guard code, then shows the library to choose the games."}
      </p>
      <pre className="mt-3 overflow-x-auto rounded-2xl border border-white/10 bg-zinc-950/90 px-4 py-3 font-mono text-xs text-zinc-200">
        {`cd ~/home-server/steam-cache\ndocker compose -f docker-compose.prod.yml --env-file .env.production run --rm prefill select-apps`}
      </pre>
      <p className="mt-3 text-sm text-muted">
        On each Windows PC, add <code className="font-mono text-foreground">192.168.20.197 lancache.steamcontent.com</code>{" "}
        to <code className="font-mono text-foreground">C:\Windows\System32\drivers\etc\hosts</code> and restart Steam.
      </p>
    </div>
  );
}

/** The top of the Steam page, from one status read: notice, space and nightly download. */
export function SteamStatusPanels({ onRunning }: { onRunning: (running: boolean) => void }) {
  const [kick, setKick] = useState(0);
  const { data: status, error } = usePolled<SteamStatus>(
    "status",
    (data) => {
      onRunning(Boolean(data?.prefill.running));
      return data?.prefill.running ? RUNNING_POLL_MS : POLL_MS;
    },
    kick,
  );

  if (!status) {
    if (error) return <Callout tone="red">{error}</Callout>;
    return (
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <PanelSkeleton height={220} />
        <PanelSkeleton height={220} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {error && <Callout tone="amber">Lost the connection, showing the last status read. {error}</Callout>}
      {!status.service.up && (
        <Callout tone="red">
          The cache is not running{status.service.detail ? `: ${status.service.detail}` : ""}. Steam downloads from the
          internet meanwhile.
        </Callout>
      )}
      <Reveal index={1}>
        <LoginNotice status={status} />
      </Reveal>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Reveal index={2} className="min-w-0">
          <SpacePanel status={status} />
        </Reveal>
        <Reveal index={3} className="min-w-0">
          <PrefillPanel status={status} onStarted={() => setKick((value) => value + 1)} />
        </Reveal>
      </div>
    </div>
  );
}

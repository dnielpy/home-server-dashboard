"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { DownloadIcon } from "@/components/icons/download-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { headerImage } from "@/components/steam/library-panel";
import { callSteam, errorMessage } from "@/components/steam/steam-client";
import { Meter } from "@/components/ui/meter";
import type { SteamApp, SteamProgress, SteamStatus, SteamWatch } from "@/lib/api";
import { Panel } from "@/components/ui/panel";
import { formatBytes, formatDuration, formatSince } from "@/lib/format";

/** A speed as the page shows it: 12.5 MB/s · 100 Mbps. */
export function formatSpeed(bytesPerSecond: number): string {
  const mbps = (bytesPerSecond * 8) / 1_000_000;
  return `${formatBytes(bytesPerSecond)}/s · ${mbps.toFixed(mbps >= 10 ? 0 : 1)} Mbps`;
}

function formatEta(seconds: number | null): string {
  if (seconds === null) return "—";
  if (seconds >= 3600) return `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min`;
  return formatDuration(seconds);
}

const PHASES: Record<SteamProgress["phase"], string> = {
  starting: "Starting…",
  preparing: "Logging in to Steam and checking the games…",
  downloading: "Downloading",
  scanning: "Reading the library from Steam (nothing is downloaded)…",
};

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="glass rounded-2xl px-4 py-3">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-sm font-medium whitespace-nowrap text-foreground tabular-nums">{value}</dd>
    </div>
  );
}

function Cover({ appId, className }: { appId: number | null | undefined; className: string }) {
  if (appId === null || appId === undefined) return null;
  // eslint-disable-next-line @next/next/no-img-element -- Steam's CDN, not this app's images
  return <img src={headerImage(appId)} alt="" loading="lazy" className={`shrink-0 object-cover ${className}`} />;
}

function Running({ progress, ids }: { progress: SteamProgress; ids: Map<string, number> }) {
  const current = progress.current;
  return (
    <div className="flex flex-col gap-4">
      <p className="flex items-center gap-2 text-sm text-muted">
        <span aria-hidden className="pulse-dot h-1.5 w-1.5 text-emerald-500" />
        {PHASES[progress.phase]}
      </p>
      {current && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between gap-3">
            <span className="flex min-w-0 items-center gap-3">
              <Cover appId={current.app_id ?? ids.get(current.name)} className="h-12 w-[103px] rounded-lg shadow-sm" />
              <span className="truncate text-lg font-semibold tracking-tight text-foreground">{current.name}</span>
            </span>
            <span className="text-2xl font-semibold tracking-tight text-foreground tabular-nums">
              {current.percent !== null ? `${current.percent.toFixed(1)}%` : "…"}
            </span>
          </div>
          <Meter percent={current.percent ?? 0} active className="h-2.5" />
          <p className="text-xs text-muted tabular-nums">
            {formatBytes(current.downloaded_bytes)}
            {current.total_bytes !== null ? ` of ${formatBytes(current.total_bytes)}` : " (working out the size…)"}
          </p>
        </div>
      )}
      {progress.speed && (
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Stat label="Speed now" value={formatSpeed(progress.speed.now_bytes_per_second)} />
          <Stat label="Average" value={formatSpeed(progress.speed.average_bytes_per_second)} />
          <Stat label="Time left" value={formatEta(progress.speed.eta_seconds)} />
        </dl>
      )}
      {(progress.queue.length > 0 || progress.done.length > 0) && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {progress.queue.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold tracking-[0.18em] text-muted uppercase">Next</h3>
              <ol className="mt-2 flex flex-col gap-1 text-sm text-foreground">
                {progress.queue.map((name) => (
                  <li key={name} className="flex min-w-0 items-center gap-2">
                    <Cover appId={ids.get(name)} className="h-6 w-[52px] rounded" />
                    <span className="truncate">{name}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
          {progress.done.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold tracking-[0.18em] text-muted uppercase">Done in this run</h3>
              <ul className="mt-2 flex flex-col gap-1 text-sm">
                {progress.done.map((app) => (
                  <li key={app.name} className="flex items-center justify-between gap-2">
                    <span className="flex min-w-0 items-center gap-2">
                      <Cover appId={ids.get(app.name)} className="h-6 w-[52px] rounded" />
                      <span className="truncate text-foreground">{app.name}</span>
                    </span>
                    <span className="shrink-0 text-xs text-muted">
                      {app.result === "downloaded"
                        ? `✓ ${app.bytes !== null ? formatBytes(app.bytes) : ""}`
                        : app.result === "failed"
                          ? "✗ failed"
                          : app.result === "no_depots"
                            ? "nothing for Windows"
                            : app.result}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** Seconds until a moment, counting down every second. */
function useCountdown(at: string | null): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!at) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [at]);
  return at ? Math.max(0, Math.round((new Date(at).getTime() - now) / 1000)) : null;
}

const BREAKS: Record<string, string> = {
  router: "the router",
  nano: "the Nano",
  provider: "the provider",
  internet: "the internet",
};

/** A stopped download that resumes on its own: waiting for internet, or for its next try. */
function Waiting({ watch }: { watch: SteamWatch }) {
  const seconds = useCountdown(watch.state === "retrying" ? watch.retry_at : null);
  const games = watch.games.join(", ");
  if (watch.state === "error") {
    return (
      <Callout tone="red">
        {watch.reason ?? "The download stopped"}. {games ? `${games} did not finish.` : ""} Resume it when you want.
      </Callout>
    );
  }
  return (
    <div className="flex flex-col gap-2 rounded-2xl border border-amber-500/30 bg-amber-500/5 px-4 py-3">
      <p className="flex items-center gap-2 text-sm font-medium text-foreground">
        <span aria-hidden className="pulse-dot h-1.5 w-1.5 text-amber-500" />
        {watch.state === "waiting_for_internet"
          ? "Waiting for internet — will resume automatically"
          : `Retrying in ${seconds !== null ? formatDuration(seconds) : "a moment"} (attempt ${watch.attempt + 1})`}
      </p>
      <p className="text-xs text-muted">
        {watch.reason ?? "The download stopped"}
        {games ? ` · ${games}` : ""}
        {watch.state === "waiting_for_internet" && watch.internet.online === false && watch.internet.break_at
          ? ` · no connection at ${BREAKS[watch.internet.break_at] ?? watch.internet.break_at}`
          : ""}
        {watch.since ? ` · since ${formatSince(watch.since)}` : ""}
      </p>
      <p className="text-xs text-muted">What was downloaded stays in the cache: it resumes where it stopped.</p>
    </div>
  );
}

function lastRun(status: SteamStatus) {
  const last = status.prefill.last;
  if (!last) return <p className="text-sm text-muted">Nothing has been downloaded yet.</p>;
  const what = last.mode === "scan" ? "Library scan" : last.app_ids.length ? "Download of one game" : "Download";
  const badge = last.cancelled ? (
    <Badge tone="amber">Cancelled</Badge>
  ) : last.exit_code === 0 ? (
    <Badge tone="green">✓ OK</Badge>
  ) : last.exit_code === null ? (
    <Badge tone="amber">Interrupted</Badge>
  ) : (
    <Badge tone="red">✗ Failed ({last.exit_code})</Badge>
  );
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
      Last: {what}, {formatSince(last.started_at)} {badge}
    </p>
  );
}

/** The download that is running, live, with the buttons that start and cancel them. */
export function DownloadsPanel({
  status,
  apps,
  onChanged,
}: {
  status: SteamStatus;
  apps: SteamApp[];
  onChanged: () => void;
}) {
  // The covers of the queue's games, which come by name
  const ids = new Map(apps.flatMap((app) => (app.app_id !== null ? [[app.name, app.app_id] as const] : [])));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { running, logged_in: loggedIn, has_selection: hasSelection, progress, watch } = status.prefill;
  const waiting = !running && watch !== null && watch.state !== "idle";

  async function act(path: string) {
    setBusy(true);
    setError(null);
    try {
      await callSteam(path, "POST");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel
      id="steam-downloads"
      title="Downloads"
      subtitle="The chosen games, downloaded through the cache when you start it"
      Icon={DownloadIcon}
      accent="violet"
      actions={
        waiting ? (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => act("prefill/resume")}
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl bg-linear-to-b from-emerald-400 to-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-[0_8px_24px_-8px_rgb(16_185_129/0.8)] transition hover:brightness-110 disabled:opacity-40"
            >
              {busy ? <Spinner className="h-3.5 w-3.5" /> : <DownloadIcon className="h-4 w-4" />}
              Resume now
            </button>
            <button
              type="button"
              onClick={() => act("prefill/cancel")}
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl bg-red-500/10 px-4 py-2 text-sm font-semibold text-red-600 ring-1 ring-red-500/30 ring-inset transition hover:bg-red-500/15 disabled:opacity-40 dark:text-red-400"
            >
              Cancel
            </button>
          </div>
        ) : running ? (
          <button
            type="button"
            onClick={() => act("prefill/cancel")}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-xl bg-red-500/10 px-4 py-2 text-sm font-semibold text-red-600 ring-1 ring-red-500/30 ring-inset transition hover:bg-red-500/15 disabled:opacity-40 dark:text-red-400"
          >
            {busy && <Spinner className="h-3.5 w-3.5" />}
            Cancel
          </button>
        ) : (
          <button
            type="button"
            onClick={() => act("prefill/run")}
            disabled={!loggedIn || !hasSelection || busy}
            className="inline-flex items-center gap-2 rounded-xl bg-linear-to-b from-emerald-400 to-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-[0_8px_24px_-8px_rgb(16_185_129/0.8)] transition hover:brightness-110 disabled:pointer-events-none disabled:opacity-40"
          >
            {busy ? <Spinner className="h-3.5 w-3.5" /> : <DownloadIcon className="h-4 w-4" />}
            Download chosen
          </button>
        )
      }
    >
      <div className="flex flex-col gap-4">
        {error && <Callout tone="red">{error}</Callout>}
        {waiting && watch ? <Waiting watch={watch} /> : null}
        {running && progress ? <Running progress={progress} ids={ids} /> : waiting ? null : running ? <p className="text-sm text-muted">Starting…</p> : lastRun(status)}
      </div>
    </Panel>
  );
}

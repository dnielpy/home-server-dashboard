"use client";

import { DiskIcon } from "@/components/icons/disk-icon";
import { Spinner } from "@/components/management/parts";
import { Meter } from "@/components/ui/meter";
import { Panel } from "@/components/ui/panel";
import type { SteamStatus } from "@/lib/api";
import { formatBytes } from "@/lib/format";

/** Lancache counts its limit in powers of 1024 (CACHE_DISK_SIZE=500g), so the cache and its limit read as 500 GB. */
function formatCacheBytes(bytes: number): string {
  return formatBytes((bytes / 1024 ** 3) * 1000 ** 3);
}

function percent(part: number, whole: number | null | undefined): number {
  return whole ? (part / whole) * 100 : 0;
}

/** The cache's size against its limit, and what is left on the external disk. */
export function SpacePanel({ status }: { status: SteamStatus }) {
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

/** What to do on the server before the prefill can run. */
export function LoginNotice({ status }: { status: SteamStatus }) {
  const { logged_in: loggedIn, has_selection: hasSelection } = status.prefill;
  if (loggedIn && hasSelection) return null;
  return (
    <div className="glass rounded-3xl p-5 xl:p-6">
      <h2 className="font-semibold tracking-tight text-foreground">
        {loggedIn ? "Choose the games to download" : "Log in to Steam on the server"}
      </h2>
      <p className="mt-1 text-sm text-muted">
        {loggedIn
          ? "No games are chosen yet. Scan the library below and tick the games to keep in the cache."
          : "Download now needs a Steam account. Log in once from a terminal on the server; it asks for the user, the password and the Steam Guard code, then shows the library to choose the games."}
      </p>
      {!loggedIn && (
        <pre className="mt-3 overflow-x-auto rounded-2xl border border-white/10 bg-zinc-950/90 px-4 py-3 font-mono text-xs text-zinc-200">
          {`cd ~/home-server/steam-cache\ndocker compose -f docker-compose.prod.yml --env-file .env.production run --rm prefill select-apps`}
        </pre>
      )}
      <p className="mt-3 text-sm text-muted">
        On each Windows PC, add <code className="font-mono text-foreground">192.168.20.197 lancache.steamcontent.com</code>{" "}
        to <code className="font-mono text-foreground">C:\Windows\System32\drivers\etc\hosts</code> and restart Steam.
      </p>
    </div>
  );
}

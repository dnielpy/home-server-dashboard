"use client";

import { useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { RefreshIcon } from "@/components/icons/refresh-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { callSteam, errorMessage } from "@/components/steam/steam-client";
import { Panel } from "@/components/ui/panel";
import type { SteamAutoUpdate } from "@/lib/api";
import { formatSince } from "@/lib/format";

const INTERVALS = [15, 30, 60, 120, 240, 360, 720, 1440];

function intervalLabel(minutes: number): string {
  return minutes < 60 ? `${minutes} min` : minutes === 60 ? "1 hour" : `${minutes / 60} hours`;
}

function lastResult(check: NonNullable<SteamAutoUpdate["last_check"]>) {
  switch (check.result) {
    case "up_to_date":
      return <Badge tone="green">✓ Everything up to date</Badge>;
    case "downloading":
      return <Badge tone="sky">Downloading {check.updates.length === 1 ? "1 update" : `${check.updates.length} updates`}</Badge>;
    case "updates_available":
      return <Badge tone="amber">{check.updates.length === 1 ? "1 update available" : `${check.updates.length} updates available`}</Badge>;
    case "nothing_chosen":
      return <Badge tone="zinc">Library read, no games chosen</Badge>;
    case "login_failed":
      return <Badge tone="red">✗ Steam login expired</Badge>;
    default:
      return <Badge tone="red">✗ Failed</Badge>;
  }
}

/** The automatic check for updates of the chosen games: on or off, how often, the last check and the next. */
export function AutoUpdatePanel({ auto, onChanged }: { auto: SteamAutoUpdate; onChanged: () => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function act(key: string, call: () => Promise<unknown>) {
    setBusy(key);
    setError(null);
    try {
      await call();
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  const check = auto.last_check;
  return (
    <Panel
      id="steam-auto-update"
      title="Auto-update"
      subtitle="Reads the library and downloads the updates of the chosen games already in the cache"
      Icon={RefreshIcon}
      accent="amber"
      actions={
        <button
          type="button"
          onClick={() => act("check", () => callSteam("auto-update/check", "POST"))}
          disabled={auto.checking || busy !== null}
          className="glass inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium text-foreground transition hover:bg-surface-hover disabled:opacity-40"
        >
          {auto.checking || busy === "check" ? <Spinner className="h-3.5 w-3.5" /> : <RefreshIcon className="h-4 w-4" />}
          {auto.checking ? "Checking…" : "Check now"}
        </button>
      }
    >
      <div className="flex flex-col gap-4">
        {error && <Callout tone="red">{error}</Callout>}
        {auto.paused === "login" && (
          <Callout tone="red">
            The Steam login saved on the server no longer works, so checks are paused. Log in again on the server (select-apps);
            checks start again on their own after that.
          </Callout>
        )}
        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex cursor-pointer items-center gap-3 text-sm text-foreground">
            <input
              type="checkbox"
              role="switch"
              checked={auto.enabled}
              disabled={busy !== null}
              onChange={() => act("toggle", () => callSteam("auto-update", "PUT", undefined, { enabled: !auto.enabled }))}
              className="h-4 w-4 accent-emerald-500"
            />
            Download updates on their own
          </label>
          <label className="inline-flex items-center gap-2 text-sm text-muted">
            every
            <select
              value={auto.interval_minutes}
              disabled={busy !== null}
              onChange={(event) =>
                act("interval", () =>
                  callSteam("auto-update", "PUT", undefined, { interval_minutes: Number(event.target.value) }),
                )
              }
              className="glass rounded-lg px-2 py-1 text-sm text-foreground"
            >
              {(INTERVALS.includes(auto.interval_minutes) ? INTERVALS : [...INTERVALS, auto.interval_minutes]).map(
                (minutes) => (
                  <option key={minutes} value={minutes}>
                    {intervalLabel(minutes)}
                  </option>
                ),
              )}
            </select>
          </label>
        </div>
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="glass rounded-2xl px-4 py-3">
            <dt className="text-xs text-muted">Last check</dt>
            <dd className="mt-1 flex flex-wrap items-center gap-2 text-sm text-foreground tabular-nums">
              {check ? (
                <>
                  {formatSince(check.at)} {lastResult(check)}
                </>
              ) : (
                "Never"
              )}
            </dd>
            {check && check.updates.length > 0 && (
              <p className="mt-1 text-xs text-muted">Updates: {check.updates.join(", ")}</p>
            )}
            {check && check.not_cached.length > 0 && (
              <p className="mt-1 text-xs text-muted">
                Not in the cache yet (download them by hand): {check.not_cached.join(", ")}
              </p>
            )}
            {check?.error && <p className="mt-1 text-xs text-red-600 dark:text-red-400">{check.error}</p>}
          </div>
          <div className="glass rounded-2xl px-4 py-3">
            <dt className="text-xs text-muted">Next check</dt>
            <dd className="mt-1 text-sm text-foreground tabular-nums">
              {auto.checking ? "Checking now…" : auto.next_check_at ? formatSince(auto.next_check_at) : auto.enabled ? "—" : "Off"}
            </dd>
            <p className="mt-1 text-xs text-muted">A check reads Steam without downloading (about 2 min).</p>
          </div>
        </dl>
      </div>
    </Panel>
  );
}

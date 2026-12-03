"use client";

import { useMemo, useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { DownloadIcon } from "@/components/icons/download-icon";
import { GamepadIcon } from "@/components/icons/gamepad-icon";
import { RefreshIcon } from "@/components/icons/refresh-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { callSteam, errorMessage } from "@/components/steam/steam-client";
import { Panel, PanelEmpty } from "@/components/ui/panel";
import type { SteamApp, SteamApps } from "@/lib/api";
import { formatBytes, formatSince } from "@/lib/format";

/** A game's cover on Steam's CDN, by its id. */
export function headerImage(appId: number): string {
  return `https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/${appId}/header.jpg`;
}

const FILTERS = {
  all: { label: "All", test: () => true },
  chosen: { label: "Chosen", test: (app: SteamApp) => app.selected },
  cached: { label: "In cache", test: (app: SteamApp) => app.state === "up_to_date" },
  updates: {
    label: "Update available",
    test: (app: SteamApp) => app.state === "needs_download" && app.last_downloaded_at !== null,
  },
  missing: {
    label: "Not cached",
    test: (app: SteamApp) => app.state === "needs_download" && app.last_downloaded_at === null,
  },
} as const;

type Filter = keyof typeof FILTERS;

function StateBadge({ app }: { app: SteamApp }) {
  switch (app.state) {
    case "up_to_date":
      return <Badge tone="green">✓ In cache</Badge>;
    case "needs_download":
      return app.last_downloaded_at ? (
        <Badge tone="amber" live>
          Update available
        </Badge>
      ) : (
        <Badge tone="amber">Not cached</Badge>
      );
    case "unavailable":
      return <Badge tone="zinc">Nothing for Windows</Badge>;
    case "downloaded":
      return <Badge tone="sky">Downloaded</Badge>;
    default:
      return <Badge tone="zinc">Not scanned</Badge>;
  }
}

/** The Steam library: tick the games to keep in the cache, download one, or read the library again. */
export function LibraryPanel({
  library,
  error,
  running,
  onChanged,
}: {
  library: SteamApps | null;
  error: string | null;
  running: boolean;
  onChanged: () => void;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  // Ticks shown straight away, before the list is read again
  const [pending, setPending] = useState<Record<number, boolean>>({});
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const shown = useMemo(() => {
    const words = query.trim().toLowerCase();
    return (library?.apps ?? []).filter(
      (app) => FILTERS[filter].test(app) && (!words || app.name.toLowerCase().includes(words)),
    );
  }, [library, query, filter]);

  async function act(key: string, call: () => Promise<unknown>) {
    setBusy(key);
    setActionError(null);
    try {
      await call();
      onChanged();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  function toggle(app: SteamApp) {
    if (!library || app.app_id === null) return;
    const appId = app.app_id;
    const selected = !(pending[appId] ?? app.selected);
    setPending((current) => ({ ...current, [appId]: selected }));
    const ids = new Set(library.selected_ids);
    if (selected) ids.add(appId);
    else ids.delete(appId);
    act(`select-${appId}`, () => callSteam("selection", "PUT", undefined, { app_ids: [...ids] })).finally(() =>
      setPending((current) => {
        const next = { ...current };
        delete next[appId];
        return next;
      }),
    );
  }

  const scanning = library?.scanning ?? false;
  return (
    <Panel
      id="steam-library"
      title="Library"
      subtitle={
        library?.scanned_at
          ? `${library.apps.length} games · read ${formatSince(library.scanned_at)} · ${formatBytes(library.selected_bytes)} chosen`
          : "Not read from Steam yet"
      }
      Icon={GamepadIcon}
      accent="emerald"
      actions={
        <button
          type="button"
          onClick={() => act("scan", () => callSteam("scan", "POST"))}
          disabled={running || busy !== null}
          className="glass inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium text-foreground transition hover:bg-surface-hover disabled:opacity-40"
        >
          {scanning || busy === "scan" ? <Spinner className="h-3.5 w-3.5" /> : <RefreshIcon className="h-4 w-4" />}
          {scanning ? "Reading…" : "Read library"}
        </button>
      }
    >
      <div className="flex flex-col gap-3">
        {actionError && <Callout tone="red">{actionError}</Callout>}
        {error && !library && <Callout tone="red">{error}</Callout>}
        {!library && !error && (
          <p className="flex items-center gap-2 text-sm text-muted">
            <Spinner className="h-3.5 w-3.5 text-emerald-500" /> Loading…
          </p>
        )}
        {library && library.apps.length === 0 && (
          <PanelEmpty height={120}>
            {scanning ? "Reading the library from Steam…" : "Press Read library to list your Steam games (about 2 min)."}
          </PanelEmpty>
        )}
        {library && library.apps.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search the library"
              aria-label="Search the library"
              className="glass min-w-48 flex-1 rounded-xl px-3 py-1.5 text-sm text-foreground placeholder:text-muted"
            />
            {(Object.keys(FILTERS) as Filter[]).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                aria-pressed={filter === key}
                className={`rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                  filter === key
                    ? "bg-emerald-500/12 text-emerald-700 ring-1 ring-emerald-500/30 ring-inset dark:text-emerald-300"
                    : "glass text-muted hover:text-foreground"
                }`}
              >
                {FILTERS[key].label} ({library.apps.filter(FILTERS[key].test).length})
              </button>
            ))}
          </div>
        )}
        {library && library.apps.length > 0 && shown.length === 0 && (
          <PanelEmpty height={80}>No games match.</PanelEmpty>
        )}
        {shown.length > 0 && (
          <ul className="flex flex-col divide-y divide-surface-border">
            {shown.map((app) => {
              const selected = app.app_id !== null ? (pending[app.app_id] ?? app.selected) : app.selected;
              return (
                <li key={app.name} className="flex flex-wrap items-center gap-3 py-2.5">
                  <input
                    type="checkbox"
                    checked={selected}
                    disabled={app.app_id === null || busy?.startsWith("select")}
                    onChange={() => toggle(app)}
                    aria-label={`Choose ${app.name}`}
                    className="h-4 w-4 accent-emerald-500"
                  />
                  {app.app_id !== null ? (
                    // eslint-disable-next-line @next/next/no-img-element -- Steam's CDN, not this app's images
                    <img
                      src={headerImage(app.app_id)}
                      alt=""
                      loading="lazy"
                      className="hidden h-9 w-[77px] shrink-0 rounded-md object-cover sm:block"
                    />
                  ) : null}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-foreground">{app.name}</span>
                    <span className="block text-xs text-muted tabular-nums">
                      {app.bytes !== null ? formatBytes(app.bytes) : "—"}
                      {app.last_downloaded_at ? ` · downloaded ${formatSince(app.last_downloaded_at)}` : ""}
                    </span>
                  </span>
                  <StateBadge app={app} />
                  <button
                    type="button"
                    onClick={() =>
                      act(`run-${app.app_id}`, () =>
                        callSteam("prefill/run", "POST", undefined, { app_ids: [app.app_id] }),
                      )
                    }
                    disabled={running || busy !== null || app.app_id === null || app.state === "unavailable"}
                    aria-label={`Download ${app.name} now`}
                    title="Download this game now"
                    className="glass inline-flex h-8 w-8 items-center justify-center rounded-xl text-muted transition hover:text-foreground disabled:opacity-30"
                  >
                    {busy === `run-${app.app_id}` ? <Spinner className="h-3.5 w-3.5" /> : <DownloadIcon className="h-4 w-4" />}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        <p className="text-xs text-muted">
          Games added to your account on a PC show up here after the next update check, or right away with Read library.
        </p>
      </div>
    </Panel>
  );
}

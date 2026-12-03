"use client";

import { useState } from "react";

import { Callout } from "@/components/management/parts";
import { AutoUpdatePanel } from "@/components/steam/auto-update-panel";
import { HitsPanel, PrefillLogPanel } from "@/components/steam/detail-panels";
import { DownloadsPanel } from "@/components/steam/downloads-panel";
import { HistoryPanel } from "@/components/steam/history-panel";
import { LibraryPanel } from "@/components/steam/library-panel";
import { LoginNotice, SpacePanel } from "@/components/steam/status-panels";
import { StorePanel } from "@/components/steam/store-panel";
import { usePolled } from "@/components/steam/steam-client";
import { PanelSkeleton } from "@/components/ui/panel";
import { Reveal } from "@/components/ui/reveal";
import type { SteamApps, SteamRun, SteamStatus } from "@/lib/api";

// While a download runs its progress is read every 2.5 seconds
const RUNNING_POLL_MS = 2_500;
const IDLE_POLL_MS = 15_000;

/** The Steam cache's page: one status read drives the rest, and an action makes every panel read again. */
export function SteamPage() {
  const [kick, setKick] = useState(0);
  const refresh = () => setKick((value) => value + 1);
  const { data: status, error } = usePolled<SteamStatus>(
    "status",
    (data) => (data?.prefill.running || data?.auto_update.checking ? RUNNING_POLL_MS : IDLE_POLL_MS),
    kick,
  );
  const running = Boolean(status?.prefill.running);
  // Read again when a run starts or ends, and often while a scan fills the library
  const library = usePolled<SteamApps>("apps", (data) => (data?.scanning ? 5_000 : 30_000), `${kick}-${running}`);
  const history = usePolled<{ runs: SteamRun[] }>("history", running ? 10_000 : 60_000, `${kick}-${running}`);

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
    <>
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
          <DownloadsPanel status={status} onChanged={refresh} />
        </Reveal>
        <Reveal index={3} className="min-w-0">
          <SpacePanel status={status} />
        </Reveal>
      </div>
      <Reveal index={4}>
        <AutoUpdatePanel auto={status.auto_update} onChanged={refresh} />
      </Reveal>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Reveal index={5} className="min-w-0">
          <LibraryPanel library={library.data} error={library.error} running={running} onChanged={refresh} />
        </Reveal>
        <Reveal index={6} className="min-w-0">
          <StorePanel selectedIds={library.data?.selected_ids ?? []} running={running} onChanged={refresh} />
        </Reveal>
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Reveal index={7} className="min-w-0">
          <HitsPanel />
        </Reveal>
        <Reveal index={8} className="min-w-0">
          <HistoryPanel runs={history.data?.runs ?? null} error={history.error} />
        </Reveal>
      </div>
      <Reveal index={9}>
        <PrefillLogPanel running={running} />
      </Reveal>
    </>
  );
}

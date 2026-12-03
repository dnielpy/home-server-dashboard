"use client";

import { Badge } from "@/components/dashboard/card";
import { ClockIcon } from "@/components/icons/clock-icon";
import { Callout } from "@/components/management/parts";
import { Panel, PanelEmpty } from "@/components/ui/panel";
import type { SteamRun } from "@/lib/api";
import { formatBytes, formatElapsed, formatSince } from "@/lib/format";

function ResultBadge({ run }: { run: SteamRun }) {
  switch (run.result) {
    case "running":
      return (
        <Badge tone="sky" live>
          Running
        </Badge>
      );
    case "ok":
      return <Badge tone="green">✓ OK</Badge>;
    case "cancelled":
      return <Badge tone="amber">Cancelled</Badge>;
    default:
      return <Badge tone="red">✗ Failed</Badge>;
  }
}

/** The last downloads and scans: when, how they ended, how long they took and what they did with each game. */
export function HistoryPanel({ runs, error }: { runs: SteamRun[] | null; error: string | null }) {
  return (
    <Panel id="steam-history" title="History" subtitle="Downloads and library reads, newest first" Icon={ClockIcon} accent="sky">
      {error && !runs && <Callout tone="red">{error}</Callout>}
      {runs && runs.length === 0 && <PanelEmpty height={120}>Nothing has run yet.</PanelEmpty>}
      {runs && runs.length > 0 && (
        <ul className="flex flex-col divide-y divide-surface-border">
          {runs.map((run) => {
            return (
              <li key={run.file} className="flex flex-col gap-1 py-2.5">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-medium text-foreground">{run.mode === "scan" ? "Library read" : "Download"}</span>
                  <span className="text-muted tabular-nums">{formatSince(run.started_at)}</span>
                  {run.duration_seconds !== null && (
                    <span className="text-muted tabular-nums">· {formatElapsed(run.duration_seconds * 1000)}</span>
                  )}
                  <span className="ml-auto">
                    <ResultBadge run={run} />
                  </span>
                </div>
                {run.mode === "download" && run.apps.length > 0 && (
                  <p className="text-xs text-muted">
                    {run.apps
                      .map((app) =>
                        app.result === "downloaded"
                          ? `${app.name} ✓ ${app.bytes !== null ? formatBytes(app.bytes) : ""}`
                          : app.result === "failed"
                            ? `${app.name} ✗`
                            : app.result === "running"
                              ? `${app.name}…`
                              : app.name,
                      )
                      .join(" · ")}
                  </p>
                )}
                {run.mode === "download" && run.apps.length === 0 && run.result === "ok" && (
                  <p className="text-xs text-muted">Everything was up to date.</p>
                )}
                {run.mode === "scan" && run.result === "ok" && (
                  <p className="text-xs text-muted">{run.apps.length} games read</p>
                )}
                {run.error && <p className="text-xs text-red-600 dark:text-red-400">{run.error}</p>}
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

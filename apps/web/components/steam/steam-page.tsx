"use client";

import { useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { DownloadIcon } from "@/components/icons/download-icon";
import { GamepadIcon } from "@/components/icons/gamepad-icon";
import { Callout } from "@/components/management/parts";
import { usePolled } from "@/components/steam/steam-client";
import { Meter } from "@/components/ui/meter";
import { Panel, PanelEmpty, PanelSkeleton } from "@/components/ui/panel";
import { Reveal } from "@/components/ui/reveal";
import type { Steam, SteamDownload } from "@/lib/api";
import { formatBytes, formatSince } from "@/lib/format";

/** A game's art from Steam's CDN: the tall cover, else the wide header, else nothing. */
function Art({ cover, header, className }: { cover: string | null; header: string | null; className: string }) {
  const [failed, setFailed] = useState(0);
  const source = [cover, header].filter(Boolean)[failed];
  if (!source) return <span className={`block bg-track ${className}`} />;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- Steam's CDN, not this app's images
    <img src={source} alt="" loading="lazy" onError={() => setFailed((v) => v + 1)} className={`object-cover ${className}`} />
  );
}

const STATES: Record<string, string> = {
  running: "Descargando",
  queued: "En cola",
  paused_for_update: "En pausa por una actualización",
  retrying: "Reintentando",
};

function DownloadRow({ download }: { download: SteamDownload }) {
  const running = download.state === "running";
  return (
    <li className="flex items-center gap-3 py-2.5">
      <Art cover={download.cover} header={download.header} className="h-[52px] w-[35px] shrink-0 rounded-md" />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex items-center justify-between gap-3">
          <span className="truncate text-sm font-medium text-foreground">{download.name}</span>
          <span className="shrink-0 text-sm text-foreground tabular-nums">
            {running && download.percent !== null ? `${download.percent.toFixed(1)}%` : ""}
          </span>
        </div>
        {running ? (
          <Meter percent={download.percent ?? 0} active className="h-1.5" />
        ) : (
          <span className="flex items-center gap-2 text-xs text-muted">
            {download.kind === "update" ? <Badge tone="amber">Actualización</Badge> : null}
            {STATES[download.state] ?? download.state}
          </span>
        )}
      </div>
    </li>
  );
}

/** Games > Steam: what the cache has and what it is downloading; Game Center manages the rest. */
export function SteamPage() {
  const { data, error } = usePolled<Steam>("", (current) =>
    current && current.downloads.length > 0 ? 3_000 : 15_000,
  );

  if (!data) {
    if (error) return <Callout tone="red">{error}</Callout>;
    return (
      <div className="flex flex-col gap-4">
        <PanelSkeleton height={180} />
        <PanelSkeleton height={260} />
      </div>
    );
  }

  const openLink = (
    <a
      href={data.game_center_url}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-2 rounded-xl bg-linear-to-b from-emerald-400 to-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-[0_8px_24px_-8px_rgb(16_185_129/0.8)] transition hover:brightness-110"
    >
      Abrir Game Center ↗
    </a>
  );

  return (
    <>
      {error && <Callout tone="amber">Se perdió la conexión; se muestra lo último leído. {error}</Callout>}
      <Reveal index={1}>
        <Panel
          id="steam-downloads"
          title="Descargas en proceso"
          subtitle={
            data.worker === "waiting_for_internet"
              ? "Esperando internet: siguen solas cuando vuelva"
              : data.worker === "scanning"
                ? "Comprobando la biblioteca de Steam"
                : `${data.downloads.length} en curso o en cola`
          }
          Icon={DownloadIcon}
          accent="violet"
          actions={openLink}
        >
          {data.downloads.length === 0 ? (
            <PanelEmpty height={90}>No se está descargando nada.</PanelEmpty>
          ) : (
            <ul className="flex flex-col divide-y divide-surface-border">
              {data.downloads.map((download, index) => (
                <DownloadRow key={`${download.app_id}-${index}`} download={download} />
              ))}
            </ul>
          )}
        </Panel>
      </Reveal>
      <Reveal index={2}>
        <Panel
          id="steam-cached"
          title="Juegos en caché"
          subtitle={`${data.cached.length} juegos guardados en el servidor`}
          Icon={GamepadIcon}
          accent="emerald"
        >
          {data.cached.length === 0 ? (
            <PanelEmpty height={90}>Todavía no hay juegos en la caché.</PanelEmpty>
          ) : (
            <ul className="grid grid-cols-[repeat(auto-fill,minmax(120px,1fr))] gap-4">
              {data.cached.map((game) => (
                <li key={game.app_id ?? game.name} className="flex flex-col gap-1.5">
                  <Art cover={game.cover} header={game.header} className="aspect-[2/3] w-full rounded-lg" />
                  <span className="line-clamp-2 text-sm leading-snug text-foreground">{game.name}</span>
                  <span className="text-xs text-muted">
                    {game.updated_at ? `Actualizado ${formatSince(game.updated_at)}` : "—"}
                    {game.bytes ? ` · ${formatBytes(game.bytes)}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </Reveal>
    </>
  );
}

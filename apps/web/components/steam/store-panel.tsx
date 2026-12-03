"use client";

import { type FormEvent, useState } from "react";

import { Badge } from "@/components/dashboard/card";
import { DownloadIcon } from "@/components/icons/download-icon";
import { GlobeIcon } from "@/components/icons/globe-icon";
import { Callout, Spinner } from "@/components/management/parts";
import { callSteam, errorMessage } from "@/components/steam/steam-client";
import { Panel, PanelEmpty } from "@/components/ui/panel";
import type { SteamStoreApp, SteamStoreItem } from "@/lib/api";

function formatPrice(item: SteamStoreItem): string {
  if (!item.price) return "Free";
  const value = (item.price.final / 100).toLocaleString("en-US", { style: "currency", currency: item.price.currency });
  return item.price.discount_percent ? `${value} (−${item.price.discount_percent}%)` : value;
}

/** Steam's store: search a game and, when it is the account's, choose it or download it now; when not, open it in
 * Steam to get it. */
export function StorePanel({
  selectedIds,
  running,
  onChanged,
}: {
  selectedIds: number[];
  running: boolean;
  onChanged: () => void;
}) {
  const [term, setTerm] = useState("");
  const [items, setItems] = useState<SteamStoreItem[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<SteamStoreApp | null>(null);
  const [opening, setOpening] = useState<number | null>(null);
  // Chosen from here before the library is read again
  const [added, setAdded] = useState<number[]>([]);

  async function search(event: FormEvent) {
    event.preventDefault();
    const words = term.trim();
    if (!words) return;
    setSearching(true);
    setError(null);
    setOpen(null);
    try {
      const body = await callSteam<{ items: SteamStoreItem[] }>(`store/search?${new URLSearchParams({ term: words })}`);
      setItems(body.items);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSearching(false);
    }
  }

  async function details(appId: number) {
    if (open?.app_id === appId) {
      setOpen(null);
      return;
    }
    setOpening(appId);
    setError(null);
    try {
      setOpen(await callSteam<SteamStoreApp>(`store/app/${appId}`));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setOpening(null);
    }
  }

  async function act(key: string, call: () => Promise<unknown>, after?: () => void) {
    setBusy(key);
    setError(null);
    try {
      await call();
      after?.();
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  const chosen = new Set([...selectedIds, ...added]);
  return (
    <Panel
      id="steam-store"
      title="Store"
      subtitle="Search Steam; your games can be added to the downloads, the others open in Steam"
      Icon={GlobeIcon}
      accent="sky"
    >
      <div className="flex flex-col gap-3">
        <form onSubmit={search} className="flex gap-2">
          <input
            type="search"
            value={term}
            onChange={(event) => setTerm(event.target.value)}
            placeholder="Search a game on Steam"
            aria-label="Search a game on Steam"
            className="glass min-w-0 flex-1 rounded-xl px-3 py-2 text-sm text-foreground placeholder:text-muted"
          />
          <button
            type="submit"
            disabled={searching || !term.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-sky-500/12 px-4 py-2 text-sm font-semibold text-sky-700 ring-1 ring-sky-500/30 ring-inset transition hover:bg-sky-500/20 disabled:opacity-40 dark:text-sky-300"
          >
            {searching && <Spinner className="h-3.5 w-3.5" />}
            Search
          </button>
        </form>
        {error && <Callout tone="red">{error}</Callout>}
        {items && items.length === 0 && <PanelEmpty height={80}>Nothing found on Steam.</PanelEmpty>}
        {items && items.length > 0 && (
          <ul className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {items.map((item) => {
              const isChosen = chosen.has(item.app_id);
              return (
                <li key={item.app_id} className="glass flex flex-col overflow-hidden rounded-2xl">
                  <button type="button" onClick={() => details(item.app_id)} className="flex items-center gap-3 p-3 text-left">
                    {item.image ? (
                      // eslint-disable-next-line @next/next/no-img-element -- Steam's CDN, not this app's images
                      <img src={item.image} alt="" loading="lazy" className="h-[43px] w-[115px] shrink-0 rounded-md object-cover" />
                    ) : null}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-foreground">{item.name}</span>
                      <span className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted">
                        {item.owned ? <Badge tone="green">Owned</Badge> : null}
                        {!item.price ? <Badge tone="violet">Free</Badge> : <span className="tabular-nums">{formatPrice(item)}</span>}
                        {item.platforms.windows === false ? <Badge tone="zinc">No Windows</Badge> : null}
                      </span>
                    </span>
                    {opening === item.app_id && <Spinner className="h-3.5 w-3.5 text-sky-500" />}
                  </button>
                  {open?.app_id === item.app_id && (
                    <div className="flex flex-col gap-2 border-t border-surface-border px-3 py-3 text-sm">
                      {open.header_image ? (
                        // eslint-disable-next-line @next/next/no-img-element -- Steam's CDN, not this app's images
                        <img src={open.header_image} alt="" className="w-full rounded-lg object-cover" />
                      ) : null}
                      <p className="text-muted">{open.short_description}</p>
                      <p className="text-xs text-muted">
                        {[open.release_date, open.developers.join(", "), open.genres.join(", ")].filter(Boolean).join(" · ")}
                      </p>
                      <p className="text-xs text-foreground">
                        {open.is_free ? "Free to play" : (open.price ?? "No price")}
                      </p>
                    </div>
                  )}
                  <div className="mt-auto flex flex-wrap gap-2 border-t border-surface-border px-3 py-2.5">
                    {item.owned ? (
                      <>
                        <button
                          type="button"
                          onClick={() =>
                            act(
                              `add-${item.app_id}`,
                              () =>
                                callSteam("selection", "PUT", undefined, {
                                  app_ids: [...chosen, item.app_id],
                                }),
                              () => setAdded((current) => [...current, item.app_id]),
                            )
                          }
                          disabled={isChosen || busy !== null}
                          className="glass inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-foreground transition hover:bg-surface-hover disabled:opacity-50"
                        >
                          {isChosen ? "✓ In downloads" : "Add to downloads"}
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            act(`run-${item.app_id}`, () =>
                              callSteam("prefill/run", "POST", undefined, { app_ids: [item.app_id] }),
                            )
                          }
                          disabled={running || busy !== null}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/12 px-3 py-1.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-500/30 ring-inset transition hover:bg-emerald-500/20 disabled:opacity-40 dark:text-emerald-300"
                        >
                          {busy === `run-${item.app_id}` ? <Spinner className="h-3 w-3" /> : <DownloadIcon className="h-3.5 w-3.5" />}
                          Download now
                        </button>
                      </>
                    ) : (
                      <>
                        <a
                          href={`https://store.steampowered.com/app/${item.app_id}`}
                          target="_blank"
                          rel="noreferrer"
                          className="glass inline-flex items-center rounded-lg px-3 py-1.5 text-xs font-medium text-foreground transition hover:bg-surface-hover"
                        >
                          Open in Steam ↗
                        </a>
                        <a
                          href={`steam://store/${item.app_id}`}
                          className="glass inline-flex items-center rounded-lg px-3 py-1.5 text-xs font-medium text-muted transition hover:text-foreground"
                        >
                          Open in the Steam app
                        </a>
                      </>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
        <p className="text-xs text-muted">
          The cache can only download games of your account. After buying or adding one in Steam, press Read library in
          the Library to see it there.
        </p>
      </div>
    </Panel>
  );
}

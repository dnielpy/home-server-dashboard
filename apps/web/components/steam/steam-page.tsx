"use client";

import { useState } from "react";

import { AppsPanel, HitsPanel, PrefillLogPanel } from "@/components/steam/detail-panels";
import { SteamStatusPanels } from "@/components/steam/status-panels";
import { Reveal } from "@/components/ui/reveal";

/** The Steam cache's panels; the log follows the prefill closely while the status says it runs. */
export function SteamPage() {
  const [running, setRunning] = useState(false);
  return (
    <>
      <SteamStatusPanels onRunning={setRunning} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Reveal index={4} className="min-w-0">
          <AppsPanel />
        </Reveal>
        <Reveal index={5} className="min-w-0">
          <HitsPanel />
        </Reveal>
      </div>
      <Reveal index={6}>
        <PrefillLogPanel running={running} />
      </Reveal>
    </>
  );
}

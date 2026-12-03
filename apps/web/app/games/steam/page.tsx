import type { Metadata } from "next";

import { GamepadIcon } from "@/components/icons/gamepad-icon";
import { Page } from "@/components/layout/page";
import { SteamPage } from "@/components/steam/steam-page";

export const metadata: Metadata = {
  title: "Steam · Games · Home Server",
};

export default function Steam() {
  return (
    <Page section="Games" title="Steam" Icon={GamepadIcon}>
      <SteamPage />
    </Page>
  );
}

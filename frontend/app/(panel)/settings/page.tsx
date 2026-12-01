import type { Metadata } from "next";
import { SettingsSection } from "@/components/admin/panel-sections";

export const metadata: Metadata = { title: "Configuración" };

export default function Page() {
  return <SettingsSection />;
}

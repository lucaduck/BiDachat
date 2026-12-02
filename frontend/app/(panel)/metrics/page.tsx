import type { Metadata } from "next";
import { MetricsSection } from "@/components/admin/panel-sections";

export const metadata: Metadata = { title: "Métricas" };

export default function Page() {
  return <MetricsSection />;
}

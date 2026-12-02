import type { Metadata } from "next";
import { SummarySection } from "@/components/admin/panel-sections";

export const metadata: Metadata = { title: "Resumen" };

export default function Page() {
  return <SummarySection />;
}

import type { Metadata } from "next";
import { DocumentsSection } from "@/components/admin/panel-sections";

export const metadata: Metadata = { title: "Documentos" };

export default function Page() {
  return <DocumentsSection />;
}

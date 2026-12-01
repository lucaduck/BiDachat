import type { ReactNode } from "react";
import { PanelRoot } from "@/components/admin/panel-root";

export default function PanelLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <PanelRoot>{children}</PanelRoot>;
}

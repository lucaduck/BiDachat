import type { Metadata } from "next";
import { AccountsSection } from "@/components/admin/panel-sections";

export const metadata: Metadata = { title: "Cuentas" };

export default function Page() {
  return <AccountsSection />;
}

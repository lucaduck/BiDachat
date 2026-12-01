import type { ReactNode } from "react";
import { ChatbotsSection } from "@/components/admin/panel-sections";

// The list and the editor share one mounted component across /chatbots,
// /chatbots/new and /chatbots/{chatbot_id}, so a draft survives creation.
export default function ChatbotsLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <>
      <ChatbotsSection />
      {children}
    </>
  );
}

import type { Metadata } from "next";
import { Suspense } from "react";
import { SubscriptionGate } from "@/components/billing/subscription-gate";
import { ChatInterface } from "@/components/chat/chat-interface";
import { listConversations } from "@/lib/api/chat";

export const metadata: Metadata = { title: "Bedrijfsassistent" };

async function ChatPage() {
  // Load conversation list server-side so the sidebar renders immediately
  const conversations = await listConversations().catch(() => []);

  return (
    <SubscriptionGate>
      <div className="-m-6 h-[calc(100vh-3.5rem)] overflow-hidden">
        <ChatInterface initialConversations={conversations} />
      </div>
    </SubscriptionGate>
  );
}

export default function AssistentPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-full items-center justify-center">
          <span className="h-6 w-6 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
        </div>
      }
    >
      <ChatPage />
    </Suspense>
  );
}

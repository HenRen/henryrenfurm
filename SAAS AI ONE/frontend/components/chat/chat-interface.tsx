"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import type { Conversation, Message } from "@/lib/types/database";
import {
  getConversation,
  listConversations,
  streamChatMessage,
} from "@/lib/api/chat";
import { MessageBubble } from "@/components/chat/message-bubble";
import { ChatInput } from "@/components/chat/chat-input";
import { ConversationSidebar } from "@/components/chat/conversation-sidebar";

interface ChatInterfaceProps {
  /** Initial conversation list loaded server-side. */
  initialConversations: Conversation[];
}

interface UIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  isStreaming?: boolean;
}

export function ChatInterface({ initialConversations }: ChatInterfaceProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeId = searchParams.get("id") ?? undefined;

  const [conversations, setConversations] =
    useState<Conversation[]>(initialConversations);
  const [messages, setMessages] = useState<UIMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);

  // Load messages when active conversation changes
  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    setIsLoading(true);
    getConversation(activeId)
      .then((conv) => {
        setMessages(
          conv.messages
            .filter((m) => m.role !== "system")
            .map((m) => ({
              id: m.id,
              role: m.role as "user" | "assistant",
              content: m.content,
            }))
        );
      })
      .catch(() => setError("Gesprek kon niet worden geladen."))
      .finally(() => setIsLoading(false));
  }, [activeId]);

  // Scroll to bottom whenever messages change
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const startNewConversation = useCallback(() => {
    router.push("/dashboard/assistent");
    setMessages([]);
    setError(null);
  }, [router]);

  const handleConversationDeleted = useCallback(
    (id: string) => {
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeId === id) startNewConversation();
    },
    [activeId, startNewConversation]
  );

  const handleSend = useCallback(
    async (text: string) => {
      setError(null);

      // Optimistically add the user message
      const tempId = `tmp-${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        { id: tempId, role: "user", content: text },
      ]);

      // Placeholder for the streaming assistant message
      const assistantId = `tmp-assistant-${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        { id: assistantId, role: "assistant", content: "", isStreaming: true },
      ]);

      let currentConvId = activeId;
      let fullContent = "";

      try {
        const stream = await streamChatMessage(text, currentConvId);
        const reader = stream.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() ?? "";

          for (const line of lines) {
            if (!line.startsWith("data: ")) continue;
            const payload = JSON.parse(line.slice(6));

            if (payload.type === "chunk") {
              fullContent += payload.content;
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: fullContent }
                    : m
                )
              );
            } else if (payload.type === "done") {
              currentConvId = payload.conversation_id;
              // Refresh conversation list if this was a new conversation
              if (!activeId) {
                const updated = await listConversations();
                setConversations(updated);
                router.replace(
                  `/dashboard/assistent?id=${currentConvId}`,
                  { scroll: false }
                );
              }
            } else if (payload.type === "error") {
              setError(payload.message ?? "Er is een fout opgetreden.");
            }
          }
        }
      } catch (err: unknown) {
        const msg =
          err instanceof Error ? err.message : "Verbindingsfout met AI service.";
        setError(msg);
      } finally {
        // Remove streaming indicator
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, isStreaming: false } : m
          )
        );
      }
    },
    [activeId, router]
  );

  return (
    <div className="flex h-full overflow-hidden">
      {/* Conversation sidebar */}
      <ConversationSidebar
        conversations={conversations}
        activeId={activeId}
        onNew={startNewConversation}
        onDeleted={handleConversationDeleted}
      />

      {/* Chat area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-3">
          {messages.length === 0 && !isLoading && (
            <div className="flex h-full flex-col items-center justify-center text-center space-y-3 opacity-60">
              <svg
                className="h-10 w-10 text-gray-300"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.5}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
                />
              </svg>
              <p className="text-sm text-gray-400">
                Stel een vraag om te beginnen.
              </p>
            </div>
          )}

          {isLoading && (
            <div className="flex justify-center py-8">
              <span className="h-5 w-5 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
            </div>
          )}

          {messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              role={msg.role}
              content={msg.content}
              isStreaming={msg.isStreaming}
            />
          ))}

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
              {error}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <ChatInput onSend={handleSend} disabled={isLoading} />
      </div>
    </div>
  );
}

import { apiFetch } from "@/lib/api/client";
import type { Conversation, Message } from "@/lib/types/database";

export interface ConversationWithMessages extends Conversation {
  messages: Message[];
}

export async function listConversations(): Promise<Conversation[]> {
  const res = await apiFetch<{ data: Conversation[] }>("/chat/conversations");
  return res.data;
}

export async function getConversation(
  id: string
): Promise<ConversationWithMessages> {
  const res = await apiFetch<{ data: ConversationWithMessages }>(
    `/chat/conversations/${id}`
  );
  return res.data;
}

export async function deleteConversation(id: string): Promise<void> {
  await apiFetch(`/chat/conversations/${id}`, { method: "DELETE" });
}

/**
 * Sends a message and returns a ReadableStream of SSE chunks.
 * Caller is responsible for reading and parsing the stream.
 */
export async function streamChatMessage(
  message: string,
  conversationId?: string
): Promise<ReadableStream<Uint8Array>> {
  const { createClient } = await import("@/lib/supabase/client");
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) throw new Error("Niet ingelogd");

  const backendUrl =
    process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

  const response = await fetch(`${backendUrl}/api/v1/chat/completions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${session.access_token}`,
    },
    body: JSON.stringify({
      message,
      ...(conversationId ? { conversation_id: conversationId } : {}),
    }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.detail?.error ?? `HTTP ${response.status}`);
  }

  if (!response.body) throw new Error("Lege streaming response");
  return response.body;
}

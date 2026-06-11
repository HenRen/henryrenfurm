"use client";

import { useRouter } from "next/navigation";
import type { Conversation } from "@/lib/types/database";
import { deleteConversation } from "@/lib/api/chat";

interface ConversationSidebarProps {
  conversations: Conversation[];
  activeId?: string;
  onNew: () => void;
  onDeleted: (id: string) => void;
}

export function ConversationSidebar({
  conversations,
  activeId,
  onNew,
  onDeleted,
}: ConversationSidebarProps) {
  const router = useRouter();

  async function handleDelete(e: React.MouseEvent, id: string) {
    e.stopPropagation();
    if (!confirm("Gesprek verwijderen?")) return;
    await deleteConversation(id);
    onDeleted(id);
  }

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-surface-border bg-white">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-surface-border px-4 py-3">
        <span className="text-sm font-semibold text-gray-700">Gesprekken</span>
        <button
          onClick={onNew}
          className="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-surface-muted hover:text-brand-500 transition-colors"
          title="Nieuw gesprek"
          aria-label="Nieuw gesprek starten"
        >
          <svg
            className="h-4 w-4"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={2}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 4v16m8-8H4"
            />
          </svg>
        </button>
      </div>

      {/* List */}
      <nav className="flex-1 overflow-y-auto p-2">
        {conversations.length === 0 ? (
          <p className="px-3 py-4 text-xs text-gray-400 text-center">
            Nog geen gesprekken.
            <br />
            Stel je eerste vraag!
          </p>
        ) : (
          <ul className="space-y-0.5">
            {conversations.map((conv) => (
              <li key={conv.id}>
                <button
                  onClick={() => router.push(`/dashboard/assistent?id=${conv.id}`)}
                  className={[
                    "group flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors",
                    activeId === conv.id
                      ? "bg-brand-50 text-brand-700 font-medium"
                      : "text-gray-600 hover:bg-surface-muted",
                  ].join(" ")}
                >
                  <span className="truncate">{conv.title}</span>
                  <span
                    onClick={(e) => handleDelete(e, conv.id)}
                    className="shrink-0 hidden group-hover:flex h-5 w-5 items-center justify-center rounded text-gray-400 hover:bg-red-50 hover:text-red-500"
                    role="button"
                    tabIndex={0}
                    aria-label="Verwijder gesprek"
                    onKeyDown={(e) => e.key === "Enter" && handleDelete(e as unknown as React.MouseEvent, conv.id)}
                  >
                    <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </nav>
    </aside>
  );
}

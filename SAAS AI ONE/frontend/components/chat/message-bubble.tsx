"use client";

import type { MessageRole } from "@/lib/types/database";

interface MessageBubbleProps {
  role: MessageRole;
  content: string;
  isStreaming?: boolean;
}

export function MessageBubble({
  role,
  content,
  isStreaming = false,
}: MessageBubbleProps) {
  const isUser = role === "user";

  return (
    <div
      className={[
        "flex w-full",
        isUser ? "justify-end" : "justify-start",
      ].join(" ")}
    >
      <div
        className={[
          "max-w-[80%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
          isUser
            ? "bg-brand-500 text-white rounded-br-sm"
            : "bg-white border border-surface-border text-gray-800 rounded-bl-sm shadow-sm",
        ].join(" ")}
      >
        {/* Preserve line breaks from the AI response */}
        {content.split("\n").map((line, i) => (
          <span key={i}>
            {line}
            {i < content.split("\n").length - 1 && <br />}
          </span>
        ))}
        {isStreaming && (
          <span className="ml-1 inline-block h-3 w-0.5 animate-pulse bg-current opacity-70" />
        )}
      </div>
    </div>
  );
}

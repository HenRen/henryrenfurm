"use client";

import { useRef } from "react";

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
}

export function ChatInput({ onSend, disabled = false }: ChatInputProps) {
  const ref = useRef<HTMLTextAreaElement>(null);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const value = ref.current?.value.trim();
    if (!value) return;
    onSend(value);
    if (ref.current) ref.current.value = "";
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Submit on Enter (not Shift+Enter)
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as unknown as React.FormEvent);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-end gap-2 border-t border-surface-border bg-white p-4"
    >
      <textarea
        ref={ref}
        rows={1}
        disabled={disabled}
        placeholder="Stel een vraag… (Enter om te versturen, Shift+Enter voor nieuwe regel)"
        onKeyDown={handleKeyDown}
        className={[
          "flex-1 resize-none rounded-xl border border-surface-border bg-surface-muted",
          "px-4 py-2.5 text-sm text-gray-900 placeholder:text-gray-400",
          "focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500",
          "disabled:opacity-50",
          "max-h-40 overflow-y-auto",
        ].join(" ")}
        onInput={(e) => {
          // Auto-grow the textarea up to max-h-40
          const el = e.currentTarget;
          el.style.height = "auto";
          el.style.height = `${el.scrollHeight}px`;
        }}
      />
      <button
        type="submit"
        disabled={disabled}
        className="btn-primary shrink-0 rounded-xl px-4 py-2.5"
        aria-label="Verstuur bericht"
      >
        <svg
          className="h-4 w-4"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"
          />
        </svg>
      </button>
    </form>
  );
}

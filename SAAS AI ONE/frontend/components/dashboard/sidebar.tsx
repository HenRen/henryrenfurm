import Link from "next/link";
import { NavLink } from "@/components/dashboard/nav-link";
import type { Tenant } from "@/lib/types/database";
import {
  getStatusColor,
  getStatusLabel,
  isSubscriptionActive,
} from "@/lib/billing/subscription";

// SVG icons — inline to avoid an icon library dependency at this stage
const Icons = {
  home: (
    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6" />
    </svg>
  ),
  chat: (
    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
    </svg>
  ),
  book: (
    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
    </svg>
  ),
  cog: (
    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
      <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
    </svg>
  ),
  lightning: (
    <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
    </svg>
  ),
};

interface SidebarProps {
  tenant: Tenant;
}

export function Sidebar({ tenant }: SidebarProps) {
  return (
    <aside className="flex h-screen w-60 shrink-0 flex-col border-r border-surface-border bg-white">
      {/* Logo + workspace name */}
      <div className="flex h-14 items-center gap-2 border-b border-surface-border px-4">
        <Link href="/dashboard" className="flex items-center gap-2 min-w-0">
          <span className="text-lg font-bold text-brand-500">AI ONE</span>
          <span className="truncate text-sm text-gray-500">{tenant.name}</span>
        </Link>
      </div>

      {/* Navigation */}
      <nav className="flex flex-1 flex-col gap-1 overflow-y-auto p-3">
        <div className="space-y-0.5">
          <NavLink href="/dashboard" label="Overzicht" icon={Icons.home} />
        </div>

        <div className="mt-4">
          <p className="mb-1 px-3 text-xs font-semibold uppercase tracking-wider text-gray-400">
            Modules
          </p>
          <div className="space-y-0.5">
            <NavLink
              href="/dashboard/assistent"
              label="Bedrijfsassistent"
              icon={Icons.chat}
            />
            <NavLink
              href="/dashboard/systemen"
              label="Systemen"
              icon={Icons.lightning}
            />
            <NavLink
              href="/dashboard/kennisbank"
              label="Kennisbank"
              icon={Icons.book}
            />
            <NavLink
              href="/dashboard/automatisering"
              label="Automatisering"
              icon={Icons.lightning}
            />
          </div>
        </div>

        <div className="mt-auto pt-4">
          <div className="space-y-0.5">
            <NavLink
              href="/dashboard/instellingen"
              label="Instellingen"
              icon={Icons.cog}
            />
          </div>
        </div>
      </nav>

      {/* Subscription status badge */}
      <div className="border-t border-surface-border p-3">
        {isSubscriptionActive(tenant.stripe_status ?? null) ? (
          <div className="flex items-center gap-2 rounded-md bg-surface-muted px-3 py-2">
            <span
              className={[
                "h-2 w-2 rounded-full",
                getStatusColor(tenant.stripe_status ?? null) === "green"
                  ? "bg-green-400"
                  : "bg-blue-400",
              ].join(" ")}
            />
            <span className="text-xs text-gray-500">
              {getStatusLabel(tenant.stripe_status ?? null)}
            </span>
          </div>
        ) : (
          <Link
            href="/dashboard/upgrade"
            className="flex items-center gap-2 rounded-md bg-amber-50 px-3 py-2 hover:bg-amber-100 transition-colors"
          >
            <span className="h-2 w-2 rounded-full bg-amber-400 shrink-0" />
            <span className="text-xs text-amber-700 font-medium truncate">
              {getStatusLabel(tenant.stripe_status ?? null)} · Upgraden
            </span>
          </Link>
        )}
      </div>
    </aside>
  );
}

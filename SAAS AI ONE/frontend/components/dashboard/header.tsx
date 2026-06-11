import { logout } from "@/lib/actions/auth";
import type { Profile } from "@/lib/types/database";

interface HeaderProps {
  profile: Profile;
}

export function Header({ profile }: HeaderProps) {
  const initials = profile.full_name
    ? profile.full_name
        .split(" ")
        .map((n) => n[0])
        .slice(0, 2)
        .join("")
        .toUpperCase()
    : "?";

  return (
    <header className="flex h-14 items-center justify-between border-b border-surface-border bg-white px-6">
      {/* Page title slot — filled by child pages via React context in future */}
      <div />

      {/* User menu */}
      <div className="flex items-center gap-3">
        {/* Avatar */}
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700">
          {initials}
        </div>

        <div className="hidden sm:block text-right">
          <p className="text-sm font-medium text-gray-900 leading-tight">
            {profile.full_name ?? "Gebruiker"}
          </p>
          <p className="text-xs text-gray-400 capitalize leading-tight">
            {profile.role}
          </p>
        </div>

        {/* Logout — Server Action in a minimal form */}
        <form action={logout}>
          <button
            type="submit"
            className="btn-secondary text-xs px-3 py-1.5"
            aria-label="Uitloggen"
          >
            Uitloggen
          </button>
        </form>
      </div>
    </header>
  );
}

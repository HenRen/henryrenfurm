import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "AI ONE",
    template: "%s | AI ONE",
  },
  description:
    "Multi-tenant AI platform — bedrijfsassistent, kennisbank en procesautomatisering.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="nl" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}

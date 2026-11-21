import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";
import "@fontsource-variable/playfair-display";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource/noto-serif-malayalam/malayalam-600.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Rekha | Change intelligence workbench",
  description: "Import, search, and inspect exact evidence from authorized sources.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

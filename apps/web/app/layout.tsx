import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";
import "@fontsource-variable/playfair-display";
import { GeistMono } from "geist/font/mono";
import "@fontsource/noto-serif-malayalam/malayalam-600.css";
import { initializeTheme } from "../src/ui/theme";
import "./utilities.css";
import "./tokens.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Rekha | Change intelligence workbench",
  description: "Import, search, and inspect exact evidence from authorized sources.",
};

export const viewport: Viewport = { viewportFit: "cover", colorScheme: "light dark" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={GeistMono.variable} suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: initializeTheme }} /></head>
      <body>{children}</body>
    </html>
  );
}

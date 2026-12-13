import type { Metadata } from "next";
import "./globals.css";
import { AppProvider } from "@/context/app-context";
import { TopBar } from "@/components/shell/top-bar";
import { CommandPalette } from "@/components/shell/command-palette";

export const metadata: Metadata = {
  title: "Knowledge Hub",
  description:
    "Monochrome project-based document storage, interconnected Markdown articles, visual boards, and MCP.",
};

const THEME_INIT_SCRIPT = `
(function(){
  try {
    var t = localStorage.getItem('kh_theme_v1');
    if (t === 'dark') document.documentElement.classList.add('dark');
  } catch (e) {}
})();
`;

/**
 * Root Next.js App Router layout providing monochrome theming, Top Bar, and Cmd+K palette.
 */
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="flex h-screen flex-col overflow-hidden bg-[var(--bg-canvas)] text-[var(--text-primary)]">
        <AppProvider>
          <TopBar />
          <main className="flex-1 overflow-hidden">{children}</main>
          <CommandPalette />
        </AppProvider>
      </body>
    </html>
  );
}

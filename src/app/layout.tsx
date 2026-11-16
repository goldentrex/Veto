import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "VETO — paper-trading risk desk",
  description:
    "Paper trading only. Multi-agent desk on Qoder Cloud Agents with a deterministic risk gate, Moomoo MCP · paper, competition Nov 17–27, 2026.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <body className="font-sans bg-[#F6F7F9] text-[#111827] dark:bg-[#0B0C0E] dark:text-[#F4F5F7] antialiased selection:bg-emerald-500/20 selection:text-emerald-900 dark:selection:text-emerald-200 transition-colors duration-150">
        {children}
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Instrument_Serif } from "next/font/google";
import { HelpProvider } from "@/components/help";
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

const instrumentSerif = Instrument_Serif({
  subsets: ["latin"],
  weight: ["400"],
  style: ["normal", "italic"],
  variable: "--font-display",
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
      className={`${inter.variable} ${jetbrainsMono.variable} ${instrumentSerif.variable}`}
      suppressHydrationWarning
    >
      <body className="font-sans bg-[#F5F6F8] text-[#0F172A] antialiased selection:bg-slate-900 selection:text-white">
        <HelpProvider>{children}</HelpProvider>
      </body>
    </html>
  );
}

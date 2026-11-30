"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PaperBadge } from "@/components/ui";
import { HelpToggle } from "@/components/help";

const LINKS = [
  { href: "/", label: "Challenge" },
  { href: "/practice", label: "Practice" },
  { href: "/playbook", label: "Playbook" },
  { href: "/sandbox", label: "Sandbox" },
  { href: "/one-pager.html", label: "One-pager" },
];

export function AppBar({ right }: { right?: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <>
      <PaperBadge />
      <div className="sticky top-6 z-40 border-b-4 border-slate-900 bg-[#f5f6f8]/92 backdrop-blur [border-bottom-style:double]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-baseline gap-x-5 gap-y-1 px-4 py-2">
          <Link href="/" className="btn-tactile rounded-[3px] font-display text-[19px] italic leading-none text-gray-900">
            Veto<span className="ml-2 hidden font-sans text-[10.5px] not-italic uppercase tracking-[0.14em] text-gray-500 sm:inline">risk desk</span>
          </Link>
          <nav aria-label="Pages" className="flex items-baseline gap-4">
            {LINKS.map((l) => {
              const active = pathname === l.href;
              return (
                <Link key={l.href} href={l.href} aria-current={active ? "page" : undefined}
                  className={`btn-tactile rounded-[3px] text-[11px] uppercase tracking-[0.1em] ${active ? "font-semibold text-gray-900 underline decoration-slate-900 decoration-2 underline-offset-[6px]" : "font-medium text-gray-500 hover:text-gray-900 hover:underline hover:underline-offset-[6px]"}`}>
                  {l.label}
                </Link>
              );
            })}
          </nav>
          <div className="ml-auto flex items-center gap-3 self-center">
            <HelpToggle />
            {right}
          </div>
        </div>
      </div>
    </>
  );
}
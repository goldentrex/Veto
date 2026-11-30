"use client";

import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useHelp } from "@/components/help";

type Pos = { x: number; y: number; place: "top" | "bottom" };

export function Tip({ text, children, className }: { text: string; children: React.ReactNode; className?: string }) {
  const { on } = useHelp();
  const ref = useRef<HTMLSpanElement>(null);
  const id = useId();
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState<Pos>({ x: 0, y: 0, place: "top" });

  const show = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const vw = window.innerWidth;
    const half = Math.min(160, vw / 2 - 12);
    const x = Math.min(Math.max(r.left + r.width / 2, half + 8), vw - half - 8);
    const place: Pos["place"] = r.top > 150 ? "top" : "bottom";
    setPos({ x, y: place === "top" ? r.top : r.bottom, place });
    setOpen(true);
  }, []);
  const hide = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    const close = () => setOpen(false);
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    return () => {
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
    };
  }, [open]);

  if (!on) return <span className={className}>{children}</span>;

  return (
    <>
      <span
        ref={ref}
        tabIndex={0}
        aria-describedby={open ? id : undefined}
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
        onKeyDown={(e) => { if (e.key === "Escape") hide(); }}
        className={`tip-trigger ${className ?? ""}`}
      >
        {children}
      </span>
      {open && typeof document !== "undefined" && createPortal(
        <span
          role="tooltip"
          id={id}
          style={{
            position: "fixed",
            left: pos.x,
            top: pos.y,
            transform: `translate(-50%, ${pos.place === "top" ? "calc(-100% - 8px)" : "8px"})`,
            zIndex: 9999,
          }}
          className="tip-bubble pointer-events-none block w-max max-w-[min(20rem,calc(100vw-1.5rem))] rounded-[4px] border border-slate-600 bg-slate-900 px-2.5 py-2 text-left text-[11.5px] font-normal normal-case leading-relaxed tracking-normal text-slate-100 shadow-xl"
        >
          {text}
        </span>,
        document.body,
      )}
    </>
  );
}
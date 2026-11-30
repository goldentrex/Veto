"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";

const KEY = "veto.help";
const HelpCtx = createContext<{ on: boolean; toggle: () => void }>({ on: true, toggle: () => {} });

export function HelpProvider({ children }: { children: React.ReactNode }) {
  const [on, setOn] = useState(true);
  useEffect(() => {
    try {
      if (window.localStorage.getItem(KEY) === "0") setOn(false);
    } catch {}
  }, []);
  const toggle = useCallback(() => {
    setOn((v) => {
      const next = !v;
      try {
        window.localStorage.setItem(KEY, next ? "1" : "0");
      } catch {}
      return next;
    });
  }, []);
  return <HelpCtx.Provider value={{ on, toggle }}>{children}</HelpCtx.Provider>;
}

export const useHelp = () => useContext(HelpCtx);

export function HelpGate({ children }: { children: React.ReactNode }) {
  const { on } = useHelp();
  return on ? <>{children}</> : null;
}

export function HelpToggle() {
  const { on, toggle } = useHelp();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label="Toggle hover help"
      title={on ? "Hover help is ON — click to hide explanations" : "Hover help is OFF — click to show explanations"}
      onClick={toggle}
      className="btn-tactile group flex items-center gap-2 rounded-[3px] px-1.5 py-1"
    >
      <span className={`smallcaps transition-colors ${on ? "text-gray-900" : "text-gray-400"}`}>help</span>
      <span
        aria-hidden
        className={`relative inline-flex h-4 w-8 shrink-0 items-center rounded-full border transition-colors duration-200 ${
          on ? "border-slate-900 bg-slate-900" : "border-gray-300 bg-gray-200"
        }`}
      >
        <span
          className={`absolute h-3 w-3 rounded-full bg-white shadow-sm transition-transform duration-200 ease-out ${
            on ? "translate-x-[18px]" : "translate-x-[2px]"
          }`}
        />
      </span>
      <span className={`font-mono text-[10px] tabular-nums transition-colors ${on ? "text-slate-900" : "text-gray-400"}`}>
        {on ? "ON" : "OFF"}
      </span>
    </button>
  );
}
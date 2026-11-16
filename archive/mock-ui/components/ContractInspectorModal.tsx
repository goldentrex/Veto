"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Copy, Check, Terminal, Sparkles } from "lucide-react";
import { CockpitState } from "@/types/veto";

interface ContractInspectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  cockpitState: CockpitState;
}

const EASE_OUT = [0.22, 1, 0.36, 1] as const;

export const ContractInspectorModal: React.FC<ContractInspectorModalProps> = ({
  isOpen,
  onClose,
  cockpitState,
}) => {
  const [copiedPrompt, setCopiedPrompt] = useState(false);

  const qoderMondayPrompt = `We are building VETO (Volatile-Event & Thesis Orchestrator) for the Moomoo x Qoder AI Trading Agent Challenge.
The Next.js Glass-Box Risk Cockpit UI is already built and reads from \`public/data/cockpit_state.json\` (and \`/api/cockpit\`).
Please scaffold and implement our 4 reusable Qoder Skills inside \`.qoder/skills/\` connected to the Moomoo OpenAPI MCP:
1. \`moomoo-regime-radar/SKILL.md\`: Queries Moomoo index K-lines & volatility to output \`regime\` and \`risk_multiplier\` (1.0x, 0.75x, 0.5x, 0.0x).
2. \`moomoo-adversarial-underwriter/SKILL.md\`: Runs our opposing-utility Bull (alpha-proposer) vs. Short-Seller Prosecutor (thesis-prosecutor) debate using \`get_capital_distribution\`, \`get_order_book\`, and \`get_option_chain\`, outputting 3 explicit numerical \`invalidation_conditions\`.
3. \`kelly-atr-guardrail/SKILL.md\`: Deterministic CRO sizing & circuit breaker skill using \`get_acc_info\`, \`get_position_list\`, and \`place_order\`.
4. \`moomoo-counterfactual-auditor/SKILL.md\`: Tracks vetoed shadow orders over 48h to compute \`counterfactual_capital_saved_usd\` and updates \`public/data/cockpit_state.json\`.`;

  const handleCopyPrompt = () => {
    navigator.clipboard.writeText(qoderMondayPrompt);
    setCopiedPrompt(true);
    setTimeout(() => setCopiedPrompt(false), 2000);
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16, ease: EASE_OUT }}
          onClick={onClose}
          className="fixed inset-0 z-50 bg-slate-950/45 dark:bg-black/80 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 6 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 4 }}
            transition={{ duration: 0.2, ease: EASE_OUT }}
            onClick={(e) => e.stopPropagation()}
            className="card-surface rounded-xl max-w-4xl w-full max-h-[88vh] flex flex-col overflow-hidden shadow-2xl"
          >
            <div className="px-5 py-3.5 border-b border-slate-200 dark:border-white/[0.06] flex items-center justify-between bg-slate-50 dark:bg-[#0D0E12]">
              <div className="flex items-center gap-2">
                <Terminal className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                <h3 className="font-mono font-semibold text-xs uppercase tracking-wider text-slate-900 dark:text-[#F4F5F7]">
                  Qoder Cloud Agent &amp; Moomoo MCP Contract (
                  <code className="text-emerald-600 dark:text-emerald-400">cockpit_state.json</code>)
                </h3>
              </div>
              <button
                onClick={onClose}
                className="btn-tactile p-1.5 rounded text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/70 dark:hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-4 flex-1">
              <div className="card-inset rounded-lg border-l-2 border-l-emerald-600 dark:border-l-emerald-400 p-4 space-y-2.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-xs font-mono font-semibold text-emerald-700 dark:text-emerald-400 flex items-center gap-1.5 uppercase">
                    <Sparkles className="w-3.5 h-3.5" />
                    Monday (Nov 16) Kickoff Prompt for Qoder IDE
                  </span>
                  <button
                    onClick={handleCopyPrompt}
                    className="btn-tactile px-3 py-1.5 rounded-md text-xs font-mono font-semibold bg-slate-900 dark:bg-[#F4F5F7] hover:bg-slate-800 dark:hover:bg-white text-white dark:text-[#0B0C0E] flex items-center gap-1.5 cursor-pointer"
                  >
                    {copiedPrompt ? (
                      <>
                        <Check className="w-3.5 h-3.5" />
                        COPIED
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        COPY PROMPT
                      </>
                    )}
                  </button>
                </div>
                <pre className="text-xs font-mono text-slate-700 dark:text-slate-300 whitespace-pre-wrap bg-white dark:bg-[#0B0C0E] p-3.5 rounded-md border border-slate-200 dark:border-white/[0.05] leading-relaxed">
                  {qoderMondayPrompt}
                </pre>
              </div>

              <div>
                <div className="text-xs font-mono text-slate-500 dark:text-slate-400 mb-1.5">
                  Live Payload (/api/cockpit):
                </div>
                <pre className="text-xs font-mono text-emerald-700 dark:text-emerald-300/90 bg-slate-50 dark:bg-[#0B0C0E] p-4 rounded-md border border-slate-200 dark:border-white/[0.05] overflow-x-auto max-h-[42vh]">
                  {JSON.stringify(cockpitState, null, 2)}
                </pre>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

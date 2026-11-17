import React from "react";

function inline(text: string, key: string): React.ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g);
  return parts.filter(Boolean).map((p, i) => {
    const k = `${key}-${i}`;
    if (p.startsWith("`") && p.endsWith("`")) return <code key={k} className="rounded bg-gray-100 px-1 font-mono text-[0.85em]">{p.slice(1, -1)}</code>;
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={k}>{p.slice(2, -2)}</strong>;
    const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(p);
    if (link) return /^(https?:|\/|#)/.test(link[2]) ? <a key={k} href={link[2]} className="underline">{link[1]}</a> : <span key={k}>{link[1]}</span>;
    return <React.Fragment key={k}>{p}</React.Fragment>;
  });
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

export function Markdown({ source }: { source: string }) {
  const lines = source.split("\n");
  const out: React.ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const k = `b${i}`;
    if (line.startsWith("```")) {
      const body: string[] = [];
      for (i++; i < lines.length && !lines[i].startsWith("```"); i++) body.push(lines[i]);
      i++;
      out.push(<pre key={k} className="overflow-auto rounded-[3px] bg-gray-900 p-3 text-xs leading-relaxed text-gray-100">{body.join("\n")}</pre>);
      continue;
    }
    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    if (h) {
      const cls = ["font-display text-2xl mt-6", "font-display text-xl mt-5", "text-base font-semibold mt-4", "text-sm font-semibold mt-3"][h[1].length - 1];
      out.push(React.createElement(`h${h[1].length}`, { key: k, className: cls }, inline(h[2], k)));
      i++;
      continue;
    }
    if (line.trim().startsWith("|") && lines[i + 1]?.trim().match(/^\|?\s*:?-{2,}/)) {
      const head = cells(line);
      const rows: string[][] = [];
      for (i += 2; i < lines.length && lines[i].trim().startsWith("|"); i++) rows.push(cells(lines[i]));
      out.push(
        <div key={k} className="overflow-auto">
          <table className="my-2 w-full text-[13px]">
            <thead><tr>{head.map((c, j) => <th key={j} className="border-b border-gray-300 px-2 py-1.5 text-left font-semibold">{inline(c, `${k}h${j}`)}</th>)}</tr></thead>
            <tbody>{rows.map((r, ri) => <tr key={ri} className="border-b border-gray-100 transition-colors hover:bg-gray-50">{r.map((c, j) => <td key={j} className="px-2 py-1.5 align-top">{inline(c, `${k}r${ri}c${j}`)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (/^\s*([-*]|\d+\.)\s+/.test(line)) {
      const items: string[] = [];
      const ordered = /^\s*\d+\./.test(line);
      for (; i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i]); i++) items.push(lines[i].replace(/^\s*([-*]|\d+\.)\s+/, ""));
      const Tag = ordered ? "ol" : "ul";
      out.push(<Tag key={k} className={`my-2 ml-5 space-y-0.5 text-sm ${ordered ? "list-decimal" : "list-disc"}`}>{items.map((t, j) => <li key={j}>{inline(t, `${k}l${j}`)}</li>)}</Tag>);
      continue;
    }
    if (!line.trim()) { i++; continue; }
    const para: string[] = [];
    for (; i < lines.length && lines[i].trim() && !/^(#|```|\s*\||\s*([-*]|\d+\.)\s)/.test(lines[i]); i++) para.push(lines[i]);
    if (para.length === 0) { para.push(line); i++; }
    out.push(<p key={k} className="my-2 text-sm leading-relaxed">{inline(para.join(" "), k)}</p>);
  }
  return <div>{out}</div>;
}

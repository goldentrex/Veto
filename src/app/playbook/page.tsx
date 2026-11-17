import fs from "fs/promises";
import path from "path";
import { Markdown } from "@/lib/markdown";
import { AppBar } from "@/components/header";

export const dynamic = "force-dynamic";

const DOCS = [
  { id: "risk-policy", file: "docs/risk-policy.v1.md", title: "Risk policy" },
  { id: "setups", file: "docs/setups.md", title: "Setups" },
];

export default async function Playbook() {
  const docs = await Promise.all(DOCS.map(async (d) => {
    const p = path.join(process.cwd(), d.file);
    try {
      const [src, st] = await Promise.all([fs.readFile(p, "utf-8"), fs.stat(p)]);
      return { ...d, src, mtime: st.mtime.toISOString() };
    } catch {
      return { ...d, src: null, mtime: null };
    }
  }));
  return (
    <main className="min-h-screen text-gray-900">
      <AppBar />
      <div className="mx-auto max-w-4xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3 border-b border-gray-300 pb-3">
          <div>
            <h1 className="font-display text-[30px] leading-none tracking-tight text-gray-900">Playbook</h1>
            <p className="smallcaps mt-2 text-gray-500">Rendered read-only from the repository · edit the markdown files, not this page</p>
          </div>
          <nav aria-label="Documents" className="flex gap-4 font-mono text-[11px] text-gray-500">
            {DOCS.map((d, i) => (
              <a key={d.id} href={`#${d.id}`} className="btn-tactile rounded-[3px] underline-offset-4 hover:text-gray-900 hover:underline">
                <span className="text-gray-400">{String(i + 1).padStart(2, "0")}</span> {d.title}
              </a>
            ))}
          </nav>
        </header>
        {docs.map((d) => (
          <article key={d.id} id={d.id} className="card-surface scroll-mt-24 rounded-[3px] p-6">
            <p className="text-[11px] font-mono text-gray-500">{d.file}{d.mtime ? ` · modified ${d.mtime.slice(0, 16).replace("T", " ")} UTC` : ""}</p>
            {d.src ? <Markdown source={d.src} /> : <p className="text-sm text-red-600">{d.file} not found.</p>}
          </article>
        ))}
      </div>
    </main>
  );
}
import fs from "fs/promises";
import path from "path";
import { Markdown } from "@/lib/markdown";
import { Nav, PaperBadge } from "@/components/ui";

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
    <main className="min-h-screen bg-[#F6F7F9] text-gray-900">
      <PaperBadge />
      <div className="mx-auto max-w-4xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold">Playbook</h1>
            <p className="text-xs text-gray-500">Rendered read-only from the repository. Edit the markdown files, not this page.</p>
          </div>
          <Nav />
        </header>
        <nav className="flex gap-3 text-xs">{DOCS.map((d) => <a key={d.id} href={`#${d.id}`} className="underline">{d.title}</a>)}</nav>
        {docs.map((d) => (
          <article key={d.id} id={d.id} className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
            <p className="text-[11px] font-mono text-gray-500">{d.file}{d.mtime ? ` · modified ${d.mtime.slice(0, 16).replace("T", " ")} UTC` : ""}</p>
            {d.src ? <Markdown source={d.src} /> : <p className="text-sm text-red-600">{d.file} not found.</p>}
          </article>
        ))}
      </div>
    </main>
  );
}

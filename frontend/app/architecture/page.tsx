import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, GitBranch } from "lucide-react";
import { ArchitectureMap } from "../../components/architecture-map";
import { Brand } from "../../components/brand";

export const metadata: Metadata = { title: "System Architecture" };

export default function ArchitecturePage() {
  return <div className="marketing architecture-page">
    <header className="marketing-header"><div className="marketing-inner header-inner"><Brand /><nav aria-label="Primary navigation"><Link href="/#platform">Platform</Link><Link href="/architecture" aria-current="page">Architecture</Link></nav><Link className="button button-primary" href="/demo">Launch demo <ArrowRight size={15} /></Link></div></header>
    <main className="marketing-inner">
      <div className="workspace-title"><div><p className="eyebrow"><GitBranch size={15} /> SYSTEM DESIGN</p><h1>SupplyFlow AI architecture</h1><p>Select a component to see its responsibilities and data interfaces.</p></div></div>
      <ArchitectureMap />
    </main>
    <footer className="marketing-inner marketing-footer"><Brand /><p>Built by <a href="https://valeriauehara.com/">Valeria Uehara</a> · AI Product Engineer</p></footer>
  </div>;
}

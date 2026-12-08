import { ArrowDownRight, ArrowRight, AudioLines, Boxes, ChartNoAxesCombined, ChevronRight, CircleCheck, GitBranch, LockKeyhole, Network, PackageCheck, ShieldCheck, Workflow } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { Brand } from "../components/brand";

const capabilities = [
  { icon: ChartNoAxesCombined, name: "Forecast what operations will need", description: "Project near-term demand from historical usage. See where tightening inventory puts production at risk, and inspect the assumptions behind each forecast." },
  { icon: Boxes, name: "Find the lowest-cost feasible plan", description: "Compare approved suppliers by landed cost, lead time, quality, and reliability. Solve for integer order quantities under real procurement constraints." },
  { icon: ShieldCheck, name: "Keep procurement decisions accountable", description: "Review evidence, see why a plan needs approval, and export a synthetic purchase order only after a reviewer approves it." },
];

export default function Home() {
  const source = process.env.NEXT_PUBLIC_SOURCE_URL || "https://github.com/vuehara22/supplyflow-ai";
  return (
    <div className="marketing">
      <header className="marketing-header">
        <div className="marketing-inner header-inner">
          <Brand />
          <nav aria-label="Primary navigation">
            <a href="#platform">Platform</a>
            <Link href="/architecture">Architecture</Link>
            <a href="#implementation">Implementation</a>
          </nav>
          <Link className="button button-outline header-demo" href="/demo">Launch demo <ArrowRight size={16} /></Link>
        </div>
      </header>
      <main>
        <section className="hero marketing-inner">
          <div className="hero-copy">
            <span className="eyebrow"><span className="status-dot" /> INDUSTRIAL SUPPLY CHAIN INTELLIGENCE</span>
            <h1><span>Predict disruptions.</span>{" "}<span>Optimize procurement.</span>{" "}<em>Keep operations moving.</em></h1>
            <p>An agentic supply chain intelligence platform that transforms fragmented operational data into explainable, cost-aware procurement decisions.</p>
            <div className="hero-actions">
              <Link className="button button-primary" href="/demo">Launch Interactive Demo <ArrowRight size={17} /></Link>
              <Link className="text-link" href="/architecture">Explore Multi-Agent Architecture <ChevronRight size={16} /></Link>
            </div>
            <div className="hero-note"><LockKeyhole size={14} /> Portfolio prototype · Synthetic data · No sign-up</div>
          </div>
          <div className="hero-visual">
            <Image src="/manufacturing-warehouse.webp" alt="Industrial warehouse with racks of machined components and packaged inventory" fill priority sizes="(max-width: 900px) 95vw, 48vw" />
            <div className="hero-image-caption">
              <div className="visual-icon"><ActivityIcon /></div>
              <div><strong>Supplier disruption</strong><small>Trace the impact from inventory to purchasing</small></div>
              <Link href="/demo" aria-label="Explore supplier disruption"><ArrowDownRight size={20} /></Link>
            </div>
          </div>
        </section>
        <section className="operations-band" aria-label="Platform workflow">
          <div className="marketing-inner operations-inner">
            <span>FROM OPERATIONAL SIGNAL TO PURCHASE PLAN</span>
            <div><AudioLines size={18} /> Forecast demand</div>
            <div><Network size={18} /> Evaluate suppliers</div>
            <div><Workflow size={18} /> Optimize landed cost</div>
            <div><CircleCheck size={18} /> Route for approval</div>
          </div>
        </section>
        <section id="platform" className="marketing-section marketing-inner">
          <div className="section-lead">
            <span className="eyebrow">THE PLATFORM</span>
            <h2>See shortages coming. Know what to order.</h2>
            <p>ERP reports, spreadsheets, and supplier emails can leave teams reacting too late. SupplyFlow brings demand, inventory, and supplier signals into one reviewable workflow.</p>
          </div>
          <div className="capability-grid">
            {capabilities.map(({ icon: Icon, name, description }) => <article key={name} className="paper capability"><span className="icon-tile"><Icon size={22} /></span><h3>{name}</h3><p>{description}</p></article>)}
          </div>
        </section>
        <section className="implementation marketing-inner" id="implementation">
          <div>
            <span className="eyebrow">ENTERPRISE IMPLEMENTATION</span>
            <h2>Bring your procurement rules into the workflow.</h2>
            <p>The prototype draws from a synthetic ERP adapter. A scoped implementation can normalize your inventory, supplier, and purchasing data, then apply your approval policies and integration boundaries.</p>
            <div className="hero-actions">
              <a className="button button-primary" href="https://valeriauehara.com/">Discuss Your Implementation <ArrowRight size={17} /></a>
              {source && <a className="text-link" href={source}><GitBranch size={16} /> View Source Code</a>}
            </div>
          </div>
          <div className="implementation-card">
            <PackageCheck size={28} />
            <h3>Estimate your business impact</h3>
            <p>Model purchasing savings, inventory carrying cost, and payback using your own assumptions.</p>
            <Link className="text-link" href="/demo?view=impact">Open the impact calculator <ArrowRight size={16} /></Link>
          </div>
        </section>
      </main>
      <footer className="marketing-inner marketing-footer"><Brand /><p>Built by <a href="https://valeriauehara.com/">Valeria Uehara</a> · AI Product Engineer</p></footer>
    </div>
  );
}

function ActivityIcon() {
  return <AudioLines size={20} aria-hidden="true" />;
}

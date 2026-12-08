import { AudioLines } from "lucide-react";
import Link from "next/link";

export function Brand({ stacked = false }: { stacked?: boolean }) {
  return (
    <Link className="brand" href="/" aria-label="SupplyFlow AI home">
      <span className="brand-icon"><AudioLines size={22} strokeWidth={2.6} aria-hidden="true" /></span>
      <span>
        <span className="brand-name">SupplyFlow AI</span>
        {stacked && <span className="brand-caption">Operations intelligence</span>}
      </span>
    </Link>
  );
}

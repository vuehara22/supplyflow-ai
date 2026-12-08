import type { Metadata } from "next";
import { Suspense } from "react";
import { CommandCenter } from "../../components/command-center";

export const metadata: Metadata = { title: "Command Center" };

export default function DemoPage() {
  return <Suspense fallback={<main className="page-loader">Loading SupplyFlow AI…</main>}><CommandCenter /></Suspense>;
}

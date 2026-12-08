import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "SupplyFlow AI — Supply Chain Intelligence", template: "%s | SupplyFlow AI" },
  description: "Predict disruptions. Optimize procurement. Keep operations moving.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}

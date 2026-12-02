import "./globals.css";
import type { ReactNode } from "react";
export const metadata = { title: "SiteGuard | Monitoring", description: "Local website health dashboard" };
export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body>{children}</body></html>;
}

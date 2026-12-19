import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "PenaltyAnalyser | Automated Goalkeeper Scouting Engine",
  description: "Multi-clip penalty biomechanics & Tell detector",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#000000] text-neutral-100 antialiased">
        <header className="border-b border-[#1F1F1F] bg-[#0A0A0A]">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link href="/" className="flex items-center gap-3">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#A3E635]" />
              <span className="font-mono text-sm font-semibold tracking-wider uppercase text-white">
                PenaltyAnalyser
              </span>
              <span className="hidden sm:inline-block rounded border border-[#1F1F1F] bg-black px-2 py-0.5 font-mono text-[11px] text-[#22D3EE]">
                GK SCOUTING ENGINE
              </span>
            </Link>
            <span className="font-mono text-xs text-neutral-500">
              YOLO-POSE + KINEMATICS
            </span>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}

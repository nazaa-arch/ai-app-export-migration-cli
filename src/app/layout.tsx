import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI App Export & Anti-Lock-In Migration Inspector",
  description:
    "Inspect proprietary AI app-builder manifests and preview portable Next.js + FastAPI code generation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

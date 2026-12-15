import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HelpDesk AI — Enterprise Agentic HR & IT Support Platform",
  description:
    "LangGraph + Official MCP SDK + PostgreSQL/pgvector + Local Ollama & Whisper Voice Support Platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}

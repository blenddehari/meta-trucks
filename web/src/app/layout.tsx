import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Meta Truck — Truck Parts",
  description: "Cabin and body parts for VOLVO, MERCEDES, MAN and SCANIA trucks.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}

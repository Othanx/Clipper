import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "Clipper — AI video repurposing", description: "Turn long videos into short-form content with Clipper." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }

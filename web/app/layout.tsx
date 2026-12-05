import type { Metadata } from "next";
import "./globals.css";

// System fonts only: next/font/google would download fonts from Google at build time (an external network call).

export const metadata: Metadata = {
  title: "Munim – order desk",
  description: "AI order desk for Indian distributors",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ClinTriage Agent",
  description:
    "Clinical intake-triage decision support. Research artifact, not a certified medical device.",
};

// Runs before first paint so the correct theme is applied with no flash:
// a stored choice wins, otherwise fall back to the OS preference.
const themeInit = `(function(){try{var t=localStorage.getItem("theme");if(t!=="light"&&t!=="dark"){t=window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";}document.documentElement.dataset.theme=t;}catch(e){document.documentElement.dataset.theme="light";}})();`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="h-full antialiased" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInit }} />
      </head>
      <body className="min-h-full">{children}</body>
    </html>
  );
}

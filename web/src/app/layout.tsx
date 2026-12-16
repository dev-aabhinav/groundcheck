import type { Metadata } from "next";
import Link from "next/link";
import { REPO_URL } from "@/lib/data";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "GroundCheck", template: "%s · GroundCheck" },
  description:
    "Checks, claim by claim, whether an AI answer is supported by its sources. It does not decide what is true.",
};

const NAV = [
  { href: "/", label: "Check" },
  { href: "/examples", label: "Examples" },
  { href: "/evaluation", label: "Evaluation" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:p-2"
        >
          Skip to content
        </a>
        <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
          <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
            <Link href="/" className="text-lg font-semibold">
              GroundCheck
            </Link>
            <ul className="flex gap-4 text-sm">
              {NAV.map((item) => (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className="text-zinc-700 hover:text-zinc-950 hover:underline dark:text-zinc-300 dark:hover:text-white"
                  >
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </header>
        <main id="main" className="mx-auto max-w-6xl px-4 py-8">
          {children}
        </main>
        <footer className="mx-auto max-w-6xl space-y-1 px-4 pb-10 text-xs text-zinc-600 dark:text-zinc-400">
          <p>
            GroundCheck checks whether an answer’s claims are supported by the sources given. It
            does not decide what is true, and its verdicts come from automatic models that make
            mistakes.
          </p>
          <p>
            <a href={REPO_URL} className="underline">
              Source code, evaluation and method
            </a>
          </p>
        </footer>
      </body>
    </html>
  );
}

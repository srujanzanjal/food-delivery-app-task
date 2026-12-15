import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";

import "./globals.css";
import { SearchBox } from "@/components/SearchBox";

export const metadata: Metadata = {
  title: "fooddelivery — order from kitchens near you",
  description: "Browse restaurants, menus and delivery times around you.",
  openGraph: {
    title: "fooddelivery",
    description: "Browse restaurants, menus and delivery times around you.",
    type: "website",
  },
  robots: { index: true, follow: true },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="sticky top-0 z-30 border-b border-stone-200/80 bg-cream/90 backdrop-blur">
          <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 sm:gap-6">
            <Link href="/" className="flex items-center gap-2">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-ember-600 text-base font-bold text-white">
                f
              </span>
              <span className="hidden text-lg font-semibold tracking-tight sm:block">
                fooddelivery
              </span>
            </Link>
            <div className="flex-1">
              <Suspense fallback={null}>
                <SearchBox />
              </Suspense>
            </div>
            <Link
              href="/cart"
              className="flex items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-2 text-sm font-medium text-stone-700 shadow-sm transition hover:border-ember-300 hover:text-ember-700"
            >
              <span aria-hidden>🛒</span>
              <span className="hidden sm:inline">Cart</span>
            </Link>
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-4 pb-20 pt-6">{children}</main>

        <footer className="border-t border-stone-200 bg-white/60">
          <div className="mx-auto max-w-6xl px-4 py-8 text-sm text-muted">
            <p className="font-medium text-ink">fooddelivery</p>
            <p className="mt-1">
              Cash on delivery ordering is live: cart, checkout, restaurant acceptance and
              rider delivery. Card and UPI payments and live rider tracking come next.
            </p>
            <p className="mt-3 flex flex-wrap gap-4 text-xs">
              <Link href="/partner" className="font-medium text-stone-600 hover:text-ember-700">
                Restaurant console
              </Link>
              <Link href="/rider" className="font-medium text-stone-600 hover:text-ember-700">
                Rider app
              </Link>
              <Link href="/admin" className="font-medium text-stone-600 hover:text-ember-700">
                Admin console
              </Link>
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}

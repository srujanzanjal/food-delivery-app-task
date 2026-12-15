"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { fetchCart } from "@/lib/shop";

/** Header cart link with a live item count. Updates on navigation and cart events. */
export function CartLink() {
  const pathname = usePathname();
  const [count, setCount] = useState(0);

  const refresh = useCallback(async () => {
    try {
      const cart = await fetchCart();
      setCount(cart?.item_count ?? 0);
    } catch {
      setCount(0);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh, pathname]);

  useEffect(() => {
    const onChange = () => void refresh();
    window.addEventListener("fd:cart-updated", onChange);
    window.addEventListener("focus", onChange);
    return () => {
      window.removeEventListener("fd:cart-updated", onChange);
      window.removeEventListener("focus", onChange);
    };
  }, [refresh]);

  return (
    <Link
      href="/cart"
      className="relative flex items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-2 text-sm font-medium text-stone-700 shadow-sm transition hover:border-ember-300 hover:text-ember-700"
    >
      <span aria-hidden>🛒</span>
      <span className="hidden sm:inline">Cart</span>
      {count > 0 ? (
        <span
          aria-label={`${count} items in cart`}
          className="absolute -right-1.5 -top-1.5 grid h-5 min-w-5 place-items-center rounded-full bg-ember-600 px-1 text-[10px] font-bold text-white"
        >
          {count}
        </span>
      ) : null}
    </Link>
  );
}

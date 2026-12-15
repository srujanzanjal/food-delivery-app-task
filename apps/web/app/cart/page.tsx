"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { queryForLocation } from "@/lib/client";
import { money } from "@/lib/format";
import { type Cart, clearCart, fetchCart, setLineQuantity } from "@/lib/shop";

export default function CartPage() {
  const [cart, setCart] = useState<Cart | null | undefined>(undefined);
  const [busyLine, setBusyLine] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setCart(await fetchCart(queryForLocation()));
    } catch {
      setError("Could not load your cart. Is the API running?");
      setCart(null);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function changeQuantity(lineId: string, quantity: number) {
    setBusyLine(lineId);
    setError(null);
    try {
      const updated = await setLineQuantity(lineId, quantity, queryForLocation());
      setCart(updated.items.length ? updated : null);
      window.dispatchEvent(new Event("fd:cart-updated"));
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not update the cart");
    } finally {
      setBusyLine(null);
    }
  }

  async function emptyCart() {
    await clearCart().catch(() => undefined);
    window.dispatchEvent(new Event("fd:cart-updated"));
    await load();
  }

  if (cart === undefined) {
    return <p className="py-16 text-center text-sm text-muted">Loading your cart…</p>;
  }

  if (cart === null) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200/80 bg-white p-10 text-center shadow-card">
        <p className="text-4xl" aria-hidden>
          🛒
        </p>
        <h1 className="mt-3 text-xl font-semibold">Your cart is empty</h1>
        <p className="mt-2 text-sm text-muted">Pick a kitchen and add something you like.</p>
        <Link
          href="/"
          className="mt-5 inline-flex rounded-full bg-ember-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-ember-700"
        >
          Browse restaurants
        </Link>
      </div>
    );
  }

  const { breakdown } = cart.quote;

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <section className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h1 className="text-xl font-semibold tracking-tight">Your cart</h1>
          <Link
            href={`/r/${cart.restaurant_slug}`}
            className="text-sm font-medium text-ember-700 hover:underline"
          >
            {cart.restaurant_name}
          </Link>
        </div>

        {error ? (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
        ) : null}

        <ul className="divide-y divide-stone-200 overflow-hidden rounded-2xl border border-stone-200 bg-white">
          {cart.items.map((line) => (
            <li key={line.line_id} className="flex items-start gap-3 p-4">
              <span
                aria-hidden
                className={`mt-1 h-3 w-3 shrink-0 rounded-full border ${
                  line.veg ? "border-leaf-600 bg-leaf-600" : "border-red-600 bg-red-600"
                }`}
              />
              <div className="flex-1">
                <p className="font-medium text-ink">{line.name}</p>
                {line.options.length > 0 ? (
                  <p className="text-xs text-muted">
                    {line.options.map((option) => `${option.group}: ${option.choice}`).join(" · ")}
                  </p>
                ) : null}
                <p className="mt-1 text-sm text-stone-700">{money(line.unit_price_paise)}</p>
              </div>
              <div className="flex items-center gap-2">
                <div className="flex items-center rounded-full border border-stone-300">
                  <button
                    type="button"
                    aria-label={`One less ${line.name}`}
                    disabled={busyLine === line.line_id}
                    onClick={() => changeQuantity(line.line_id, line.quantity - 1)}
                    className="px-2.5 py-1 text-sm text-stone-600 hover:text-ember-700 disabled:opacity-50"
                  >
                    −
                  </button>
                  <span className="min-w-6 text-center text-sm font-medium">{line.quantity}</span>
                  <button
                    type="button"
                    aria-label={`One more ${line.name}`}
                    disabled={busyLine === line.line_id}
                    onClick={() => changeQuantity(line.line_id, line.quantity + 1)}
                    className="px-2.5 py-1 text-sm text-stone-600 hover:text-ember-700 disabled:opacity-50"
                  >
                    +
                  </button>
                </div>
                <span className="w-16 text-right text-sm font-semibold">
                  {money(line.line_total_paise)}
                </span>
              </div>
            </li>
          ))}
        </ul>

        <button
          type="button"
          onClick={emptyCart}
          className="text-sm font-medium text-stone-500 hover:text-red-600"
        >
          Empty the cart
        </button>
      </section>

      <aside className="h-fit rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Bill</h2>
        <dl className="mt-3 space-y-1.5 text-sm">
          <Row label="Item total" value={money(breakdown.item_total_paise)} />
          <Row label="Packaging" value={money(breakdown.packaging_paise)} />
          <Row label="Delivery" value={money(breakdown.delivery_fee_paise)} />
          <Row label="Platform fee" value={money(breakdown.platform_fee_paise)} />
          <Row label="Taxes" value={money(breakdown.tax_paise)} />
          <div className="!mt-3 flex items-center justify-between border-t border-stone-200 pt-3 text-base font-semibold">
            <dt>To pay</dt>
            <dd>{money(breakdown.total_paise)}</dd>
          </div>
        </dl>

        {!breakdown.meets_minimum ? (
          <p className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Add {money(breakdown.shortfall_paise)} more to reach this kitchen&apos;s minimum order.
          </p>
        ) : null}

        <Link
          href="/checkout"
          aria-disabled={!breakdown.meets_minimum || !cart.restaurant_is_open}
          className={`mt-4 flex items-center justify-center rounded-full px-5 py-2.5 text-sm font-semibold text-white transition ${
            breakdown.meets_minimum && cart.restaurant_is_open
              ? "bg-ember-600 hover:bg-ember-700"
              : "pointer-events-none bg-stone-300"
          }`}
        >
          {cart.restaurant_is_open ? "Continue to checkout" : "Kitchen is closed"}
        </Link>
        <p className="mt-2 text-center text-xs text-muted">Cash on delivery</p>
      </aside>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between text-stone-600">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

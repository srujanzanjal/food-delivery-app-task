"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { money } from "@/lib/format";
import { type Order, cancelOrder, fetchOrder } from "@/lib/shop";

export function OrderView({ orderId }: { orderId: string }) {
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stopped = false;

    async function pull(first: boolean) {
      try {
        const next = await fetchOrder(orderId);
        if (!stopped) {
          setOrder(next);
          setError(null);
        }
      } catch (failure) {
        if (!stopped && first) {
          const typed = failure as { code?: string; message?: string };
          setError(
            typed.code === "AUTH_REQUIRED"
              ? "Sign in on the checkout page to see this order."
              : (typed.message ?? "Could not load this order"),
          );
        }
      }
    }

    void pull(true);
    // Poll so accepted -> dispatched -> delivered appear without a manual reload.
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void pull(false);
    }, 5000);

    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [orderId]);

  async function cancel() {
    setBusy(true);
    try {
      setOrder(await cancelOrder(orderId, "Changed my mind"));
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not cancel");
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200/80 bg-white p-10 text-center shadow-card">
        <p className="font-medium">{error}</p>
        <Link href="/checkout" className="mt-3 inline-block text-sm font-medium text-ember-700 hover:underline">
          Go to checkout
        </Link>
      </div>
    );
  }

  if (!order) {
    return <p className="py-16 text-center text-sm text-muted">Loading your order…</p>;
  }

  const cancelled = order.status === "cancelled";

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <section className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-card">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-ember-700">
              {cancelled ? "Cancelled" : "Order placed"}
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight">{order.order_number}</h1>
            <p className="mt-1 text-sm text-muted">
              {order.restaurant_name} ·{" "}
              {order.items.reduce((sum, item) => sum + item.quantity, 0) === 1
                ? "1 item"
                : `${order.items.reduce((sum, item) => sum + item.quantity, 0)} items`}{" "}
              · {money(order.pricing.total_paise)}
            </p>
          </div>
          <div className="text-right">
            <p className="text-sm font-semibold capitalize text-ink">{order.status}</p>
            <p className="text-[11px] text-stone-400">updates every 5s</p>
            {order.eta_minutes && !cancelled ? (
              <p className="text-xs text-muted">About {order.eta_minutes} min</p>
            ) : null}
          </div>
        </div>

        <div className="mt-4 space-y-1 border-t border-stone-100 pt-4 text-sm">
          <p className="text-stone-600">
            Paying by cash on delivery · {order.payment_status}
          </p>
          <p className="text-stone-600">
            {order.address.line1}, {order.address.city} {order.address.pincode}
          </p>
        </div>

        <ol className="mt-5 space-y-3">
          {order.timeline.map((entry, index) => (
            <li key={`${entry.at}-${index}`} className="flex gap-3 text-sm">
              <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-ember-500" aria-hidden />
              <span>
                <span className="font-medium capitalize">{entry.event}</span>
                <span className="text-muted"> · {new Date(entry.at).toLocaleTimeString()}</span>
                {entry.note ? <span className="block text-xs text-muted">{entry.note}</span> : null}
              </span>
            </li>
          ))}
        </ol>

        {order.status === "placed" ? (
          <button
            type="button"
            onClick={cancel}
            disabled={busy}
            className="mt-5 text-sm font-medium text-stone-500 hover:text-red-600 disabled:opacity-50"
          >
            {busy ? "Cancelling…" : "Cancel this order"}
          </button>
        ) : null}
      </section>

      <section className="rounded-2xl border border-stone-200 bg-white p-5">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Bill</h2>
        <ul className="mt-3 space-y-1 text-sm text-stone-700">
          {order.items.map((item) => (
            <li key={item.menu_item_id + item.name} className="flex justify-between gap-3">
              <span>
                {item.quantity} × {item.name}
                {item.options.length > 0 ? (
                  <span className="block text-xs text-muted">
                    {item.options.map((option) => `${option.group}: ${option.choice}`).join(" · ")}
                  </span>
                ) : null}
              </span>
              <span>{money(item.line_total_paise)}</span>
            </li>
          ))}
        </ul>
        <dl className="mt-3 space-y-1 border-t border-stone-200 pt-3 text-sm text-stone-600">
          <div className="flex justify-between">
            <dt>Packaging</dt>
            <dd>{money(order.pricing.packaging_paise)}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Delivery</dt>
            <dd>{money(order.pricing.delivery_fee_paise)}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Platform fee</dt>
            <dd>{money(order.pricing.platform_fee_paise)}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Taxes</dt>
            <dd>{money(order.pricing.tax_paise)}</dd>
          </div>
          <div className="flex justify-between border-t border-stone-200 pt-2 text-base font-semibold text-ink">
            <dt>Total</dt>
            <dd>{money(order.pricing.total_paise)}</dd>
          </div>
        </dl>
      </section>

      <div className="flex flex-wrap gap-3">
        <Link href="/" className="text-sm font-medium text-ember-700 hover:underline">
          Order something else
        </Link>
        <Link href="/orders" className="text-sm font-medium text-stone-600 hover:underline">
          All orders
        </Link>
      </div>
    </div>
  );
}

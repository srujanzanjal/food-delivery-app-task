"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { money } from "@/lib/format";
import { type Order, fetchOrders } from "@/lib/shop";

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchOrders()
      .then((result) => setOrders(result.orders))
      .catch((failure: { code?: string; message?: string }) => {
        setError(
          failure.code === "AUTH_REQUIRED"
            ? "Sign in on the checkout page to see your orders."
            : (failure.message ?? "Could not load your orders"),
        );
        setOrders([]);
      });
  }, []);

  if (orders === null) {
    return <p className="py-16 text-center text-sm text-muted">Loading your orders…</p>;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-xl font-semibold tracking-tight">Your orders</h1>

      {error ? <p className="text-sm text-stone-600">{error}</p> : null}

      {orders.length === 0 && !error ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">No orders yet</p>
          <Link href="/" className="mt-2 inline-block text-sm font-medium text-ember-700 hover:underline">
            Find something to eat
          </Link>
        </div>
      ) : null}

      <ul className="space-y-2">
        {orders.map((order) => (
          <li key={order.id}>
            <Link
              href={`/orders/${order.id}`}
              className="flex items-center justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4 hover:border-ember-300"
            >
              <span>
                <span className="block font-medium">{order.restaurant_name}</span>
                <span className="block text-xs text-muted">
                  {order.order_number} · {new Date(order.placed_at).toLocaleString()}
                </span>
              </span>
              <span className="text-right">
                <span className="block text-sm font-semibold">
                  {money(order.pricing.total_paise)}
                </span>
                <span className="block text-xs capitalize text-stone-500">{order.status}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

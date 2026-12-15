"use client";

import { useCallback, useEffect, useState } from "react";

import { money } from "@/lib/format";
import { type Order, partnerAction, partnerOrders } from "@/lib/shop";

const ACTIVE = "placed,accepted,preparing,ready,dispatched";

export function OrdersBoard() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setOrders(await partnerOrders(ACTIVE));
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load orders");
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 8000);
    return () => clearInterval(timer);
  }, [load]);

  async function act(
    orderId: string,
    action: "accept" | "preparing" | "ready" | "reject",
    payload: Record<string, unknown> = {},
  ) {
    setBusy(orderId + action);
    setError(null);
    try {
      await partnerAction(orderId, action, payload);
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That action did not go through");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted">Refreshes every 8 seconds.</p>
        <button
          type="button"
          onClick={() => void load()}
          className="rounded-full border border-stone-200 bg-white px-4 py-1.5 text-sm font-medium text-stone-700 shadow-sm hover:border-ember-300"
        >
          Refresh
        </button>
      </div>

      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}

      {orders.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">No live orders</p>
          <p className="mt-1 text-sm text-muted">
            New orders appear here as soon as a customer checks out.
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {orders.map((order) => (
            <li key={order.id} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-card">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">
                    {order.order_number}
                    <span className="ml-2 rounded-full bg-stone-100 px-2 py-0.5 text-xs font-medium capitalize text-stone-600">
                      {order.status}
                    </span>
                  </p>
                  <p className="mt-1 text-sm text-stone-600">
                    {order.items.map((item) => `${item.quantity} × ${item.name}`).join(", ")}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {order.delivery_status} · {order.payment_method.toUpperCase()} ·{" "}
                    {order.address.line1}, {order.address.city}
                  </p>
                </div>
                <p className="text-base font-semibold">{money(order.pricing.total_paise)}</p>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                {order.status === "placed" ? (
                  <>
                    <button
                      type="button"
                      onClick={() => act(order.id, "accept", { prep_time_min: 20 })}
                      disabled={busy === order.id + "accept"}
                      className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:opacity-60"
                    >
                      {busy === order.id + "accept" ? "Accepting…" : "Accept · 20 min"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const reason = window.prompt("Why are you rejecting this order?");
                        if (reason && reason.trim().length >= 3) {
                          void act(order.id, "reject", { reason: reason.trim() });
                        }
                      }}
                      className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-red-300 hover:text-red-700"
                    >
                      Reject
                    </button>
                  </>
                ) : null}

                {order.status === "accepted" ? (
                  <>
                    <button
                      type="button"
                      onClick={() => act(order.id, "preparing")}
                      disabled={busy === order.id + "preparing"}
                      className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-ember-300"
                    >
                      Start preparing
                    </button>
                    <button
                      type="button"
                      onClick={() => act(order.id, "ready")}
                      disabled={busy === order.id + "ready"}
                      className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:opacity-60"
                    >
                      Mark packed
                    </button>
                  </>
                ) : null}

                {order.status === "preparing" ? (
                  <button
                    type="button"
                    onClick={() => act(order.id, "ready")}
                    disabled={busy === order.id + "ready"}
                    className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:opacity-60"
                  >
                    Mark packed
                  </button>
                ) : null}

                {order.status === "ready" || order.status === "dispatched" ? (
                  <p className="text-xs text-stone-500">
                    {order.rider_name ? `Rider: ${order.rider_name}` : "Waiting for a rider"}
                  </p>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

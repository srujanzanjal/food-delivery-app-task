"use client";

import { useCallback, useEffect, useState } from "react";

import { money } from "@/lib/format";
import {
  type PartnerShop,
  getPartnerShop,
  setPartnerAvailability,
  updatePartnerShop,
} from "@/lib/partner";

export function ShopSettings() {
  const [shop, setShop] = useState<PartnerShop | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ prep: "25", packaging: "15", minOrder: "199" });

  const load = useCallback(async () => {
    try {
      const next = await getPartnerShop();
      setShop(next);
      setForm({
        prep: String(next.restaurant.prep_time_min),
        packaging: String(Math.round(next.restaurant.packaging_fee_paise / 100)),
        minOrder: String(Math.round(next.restaurant.min_order_paise / 100)),
      });
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load the shop");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function guard(action: () => Promise<unknown>, success?: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      await load();
      if (success) setNotice(success);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not save");
    } finally {
      setBusy(false);
    }
  }

  if (!shop) {
    return error ? (
      <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
    ) : (
      <p className="py-10 text-center text-sm text-muted">Loading your shop…</p>
    );
  }

  return (
    <div className="space-y-5">
      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
      {notice ? (
        <p className="rounded-xl bg-leaf-500/10 px-3 py-2 text-sm text-leaf-600">{notice}</p>
      ) : null}

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold">{shop.restaurant.name}</h2>
            <p className="text-sm text-muted">
              Status: <span className="capitalize">{shop.status}</span> · hours {shop.restaurant.opens_at}–
              {shop.restaurant.closes_at}
            </p>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              shop.restaurant.is_open
                ? "bg-leaf-500/10 text-leaf-600"
                : "bg-stone-100 text-stone-500"
            }`}
          >
            {shop.restaurant.is_open ? "Open for orders" : "Closed to customers"}
          </span>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => guard(() => setPartnerAvailability(true), "You are taking orders.")}
            className="rounded-full bg-leaf-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-leaf-500 disabled:opacity-60"
          >
            Open now
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => guard(() => setPartnerAvailability(false), "Orders paused.")}
            className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-red-300 hover:text-red-700"
          >
            Pause orders
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              guard(() => setPartnerAvailability(null), "Following your opening hours.")
            }
            className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-ember-300"
          >
            Follow opening hours
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="font-semibold">Kitchen numbers</h2>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <label className="text-xs font-medium text-stone-500">
            Prep time (min)
            <input
              value={form.prep}
              onChange={(event) => setForm({ ...form, prep: event.target.value })}
              inputMode="numeric"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Packaging (₹)
            <input
              value={form.packaging}
              onChange={(event) => setForm({ ...form, packaging: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Minimum order (₹)
            <input
              value={form.minOrder}
              onChange={(event) => setForm({ ...form, minOrder: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
        </div>
        <p className="mt-2 text-xs text-muted">
          Customers see these on your menu. A minimum order below {money(19900)} keeps small
          baskets possible.
        </p>
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            guard(
              () =>
                updatePartnerShop({
                  prep_time_min: Math.max(5, Math.min(240, Number(form.prep) || 25)),
                  packaging_fee_paise: Math.round((Number(form.packaging) || 0) * 100),
                  min_order_paise: Math.round((Number(form.minOrder) || 0) * 100),
                }),
              "Saved.",
            )
          }
          className="mt-3 rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
        >
          {busy ? "Saving…" : "Save changes"}
        </button>
      </section>
    </div>
  );
}

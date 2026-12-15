"use client";

import { useCallback, useEffect, useState } from "react";

import { type AdminRider, adminRegisterRider, adminRiders } from "@/lib/admin";
import { money } from "@/lib/format";

const STATUS_STYLE: Record<string, string> = {
  available: "bg-leaf-500/10 text-leaf-600",
  on_delivery: "bg-amber-100 text-amber-800",
  offline: "bg-stone-100 text-stone-600",
};

export function RidersPanel() {
  const [riders, setRiders] = useState<AdminRider[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [form, setForm] = useState({ phone: "", name: "" });

  const load = useCallback(async () => {
    try {
      setRiders(await adminRiders());
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load riders");
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function register() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const rider = await adminRegisterRider({
        phone: form.phone.trim(),
        name: form.name.trim() || undefined,
      });
      setNotice(`${rider.name ?? "Rider"} added to the roster. They can sign in at /rider.`);
      setForm({ phone: "", name: "" });
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not register the rider");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
      {notice ? (
        <p className="rounded-xl bg-leaf-500/10 px-3 py-2 text-sm text-leaf-600">{notice}</p>
      ) : null}

      <ul className="space-y-2">
        {riders.map((rider) => (
          <li
            key={rider.rider_id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-card"
          >
            <div>
              <p className="font-semibold">
                {rider.name ?? "Unnamed rider"}
                <span
                  className={`ml-2 rounded-full px-2 py-0.5 text-xs font-medium ${
                    STATUS_STYLE[rider.status] ?? "bg-stone-100 text-stone-600"
                  }`}
                >
                  {rider.status.replace("_", " ")}
                </span>
              </p>
              <p className="text-xs text-muted">
                {rider.deliveries_completed} delivered · {money(rider.cash_in_hand_paise)} cash in
                hand
              </p>
            </div>
          </li>
        ))}
        {loaded && riders.length === 0 ? (
          <li className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-muted">
            No riders on the roster yet.
          </li>
        ) : null}
      </ul>

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="font-semibold">Add a rider</h2>
        <p className="mt-1 text-xs text-muted">
          They sign in at /rider with this phone number. The OTP is echoed locally in dev mode.
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <input
            value={form.phone}
            onChange={(event) => setForm({ ...form, phone: event.target.value })}
            inputMode="tel"
            placeholder="Phone, e.g. 98765 43210"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <input
            value={form.name}
            onChange={(event) => setForm({ ...form, name: event.target.value })}
            placeholder="Name"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            disabled={busy || form.phone.trim().length < 8}
            onClick={register}
            className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300 sm:col-span-2"
          >
            {busy ? "Adding…" : "Add to roster"}
          </button>
        </div>
      </section>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";

import { type AdminZone, adminCreateZone, adminPatchZone, adminZones } from "@/lib/admin";
import { money } from "@/lib/format";

/** A square around the centre is enough to start; the API accepts any polygon ring. */
function squareAround(latitude: number, longitude: number, radiusKm: number): number[][] {
  const dLat = radiusKm / 111.0;
  const dLng = radiusKm / (111.0 * Math.cos((latitude * Math.PI) / 180));
  return [
    [longitude - dLng, latitude - dLat],
    [longitude + dLng, latitude - dLat],
    [longitude + dLng, latitude + dLat],
    [longitude - dLng, latitude + dLat],
  ];
}

export function ZonesPanel() {
  const [zones, setZones] = useState<AdminZone[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [form, setForm] = useState({
    city: "Pune",
    name: "",
    latitude: "18.5596",
    longitude: "73.7808",
    radius: "5",
    baseFee: "25",
    perKm: "7",
  });

  const load = useCallback(async () => {
    try {
      setZones(await adminZones());
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load zones");
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function guard(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That did not work");
    } finally {
      setBusy(false);
    }
  }

  const lat = Number(form.latitude);
  const lng = Number(form.longitude);
  const radius = Number(form.radius);
  const valid =
    form.name.trim().length >= 2 &&
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= -90 &&
    lat <= 90 &&
    lng >= -180 &&
    lng <= 180 &&
    radius > 0 &&
    radius <= 50;

  return (
    <div className="space-y-5">
      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}

      <ul className="space-y-3">
        {zones.map((zone) => (
          <li
            key={zone.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-card"
          >
            <div>
              <p className="font-semibold">
                {zone.name}, {zone.city}
                {!zone.active ? (
                  <span className="ml-2 rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-500">
                    paused
                  </span>
                ) : null}
              </p>
              <p className="text-xs text-muted">
                centre {zone.center_latitude.toFixed(4)}, {zone.center_longitude.toFixed(4)} ·{" "}
                {money(zone.base_delivery_fee_paise)} base + {money(zone.per_km_fee_paise)}/km ·
                radius {zone.max_delivery_radius_km} km
              </p>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => guard(() => adminPatchZone(zone.id, { active: !zone.active }))}
              className={`rounded-full px-4 py-1.5 text-sm font-medium ${
                zone.active
                  ? "border border-stone-300 text-stone-700 hover:border-red-300 hover:text-red-700"
                  : "bg-leaf-600 text-white hover:bg-leaf-500"
              }`}
            >
              {zone.active ? "Pause zone" : "Activate zone"}
            </button>
          </li>
        ))}
        {loaded && zones.length === 0 ? (
          <li className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-muted">
            No zones yet. Create one below and restaurants can go live inside it.
          </li>
        ) : null}
      </ul>

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="font-semibold">Create a zone</h2>
        <p className="mt-1 text-xs text-muted">
          The zone is a square of the chosen radius around the centre point. The same radius caps
          how far a kitchen can deliver.
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <label className="text-xs font-medium text-stone-500">
            Area name
            <input
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              placeholder="e.g. Kothrud"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            City
            <input
              value={form.city}
              onChange={(event) => setForm({ ...form, city: event.target.value })}
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Radius (km)
            <input
              value={form.radius}
              onChange={(event) => setForm({ ...form, radius: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Centre latitude
            <input
              value={form.latitude}
              onChange={(event) => setForm({ ...form, latitude: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Centre longitude
            <input
              value={form.longitude}
              onChange={(event) => setForm({ ...form, longitude: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Base fee (₹)
            <input
              value={form.baseFee}
              onChange={(event) => setForm({ ...form, baseFee: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
          <label className="text-xs font-medium text-stone-500">
            Per km beyond 3 km (₹)
            <input
              value={form.perKm}
              onChange={(event) => setForm({ ...form, perKm: event.target.value })}
              inputMode="decimal"
              className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm text-ink"
            />
          </label>
        </div>
        <button
          type="button"
          disabled={!valid || busy}
          onClick={() =>
            guard(async () => {
              await adminCreateZone({
                city: form.city.trim(),
                name: form.name.trim(),
                center_latitude: lat,
                center_longitude: lng,
                boundary_points: squareAround(lat, lng, radius),
                base_delivery_fee_paise: Math.round((Number(form.baseFee) || 0) * 100),
                per_km_fee_paise: Math.round((Number(form.perKm) || 0) * 100),
                max_delivery_radius_km: radius,
              });
              setForm({ ...form, name: "" });
            })
          }
          className="mt-3 rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
        >
          {busy ? "Saving…" : "Create zone"}
        </button>
      </section>
    </div>
  );
}

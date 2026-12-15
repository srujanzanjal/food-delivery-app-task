"use client";

import { useCallback, useEffect, useState } from "react";

import {
  type AdminRestaurant,
  type AdminZone,
  adminApprove,
  adminPause,
  adminPublish,
  adminReject,
  adminRestaurants,
  adminZones,
} from "@/lib/admin";

const FILTERS = [
  { id: "applied", label: "Applications" },
  { id: "approved", label: "Approved" },
  { id: "live", label: "Live" },
  { id: "paused", label: "Paused" },
  { id: "rejected", label: "Rejected" },
  { id: "all", label: "All" },
];

const STATUS_STYLE: Record<string, string> = {
  live: "bg-leaf-500/10 text-leaf-600",
  approved: "bg-sky-100 text-sky-700",
  applied: "bg-amber-100 text-amber-800",
  paused: "bg-stone-100 text-stone-600",
  rejected: "bg-red-50 text-red-700",
};

export function VendorsPanel() {
  const [filter, setFilter] = useState("applied");
  const [restaurants, setRestaurants] = useState<AdminRestaurant[]>([]);
  const [zones, setZones] = useState<AdminZone[]>([]);
  const [zoneChoice, setZoneChoice] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      const [list, zoneList] = await Promise.all([
        adminRestaurants(filter === "all" ? undefined : filter),
        adminZones(),
      ]);
      setRestaurants(list);
      setZones(zoneList);
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load vendors");
    } finally {
      setLoaded(true);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(key: string, action: () => Promise<unknown>) {
    setBusy(key);
    setError(null);
    try {
      await action();
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That action did not go through");
    } finally {
      setBusy(null);
    }
  }

  const zoneName = (id: string | null) => zones.find((zone) => zone.id === id)?.name ?? "No zone";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {FILTERS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setFilter(item.id)}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              filter === item.id
                ? "bg-ember-600 text-white"
                : "border border-stone-200 bg-white text-stone-600 hover:border-ember-300"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}

      {loaded && restaurants.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">Nothing here</p>
          <p className="mt-1 text-sm text-muted">
            {filter === "applied"
              ? "New vendor applications will appear in this list."
              : "No vendors with this status."}
          </p>
        </div>
      ) : null}

      <ul className="space-y-3">
        {restaurants.map((restaurant) => {
          const choice = zoneChoice[restaurant.id] ?? zones[0]?.id ?? "";
          return (
            <li key={restaurant.id} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-card">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">
                    {restaurant.name}
                    <span
                      className={`ml-2 rounded-full px-2 py-0.5 text-xs font-medium capitalize ${
                        STATUS_STYLE[restaurant.status] ?? "bg-stone-100 text-stone-600"
                      }`}
                    >
                      {restaurant.status}
                    </span>
                  </p>
                  <p className="mt-1 text-sm text-stone-600">
                    {restaurant.cuisines.join(" · ")} · {restaurant.address.line1},{" "}
                    {restaurant.address.city} {restaurant.address.pincode}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    Owner {restaurant.owner_phone ?? "unknown"} · {restaurant.menu_item_count} dishes
                    · zone {zoneName(restaurant.zone_id)} · commission {restaurant.commission_pct}%
                    {restaurant.fssai_license ? ` · FSSAI ${restaurant.fssai_license}` : ""}
                  </p>
                  {restaurant.rejection_reason ? (
                    <p className="mt-1 text-xs text-red-700">
                      Rejected: {restaurant.rejection_reason}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                {restaurant.status === "applied" ? (
                  <>
                    <select
                      value={choice}
                      onChange={(event) =>
                        setZoneChoice({ ...zoneChoice, [restaurant.id]: event.target.value })
                      }
                      className="rounded-xl border border-stone-300 px-2 py-1.5 text-sm"
                    >
                      {zones.length === 0 ? <option value="">Create a zone first</option> : null}
                      {zones.map((zone) => (
                        <option key={zone.id} value={zone.id}>
                          {zone.name}, {zone.city}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      disabled={busy === restaurant.id + "approve" || !choice}
                      onClick={() =>
                        run(restaurant.id + "approve", () =>
                          adminApprove(restaurant.id, { zone_id: choice, commission_pct: 18 }),
                        )
                      }
                      className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
                    >
                      {busy === restaurant.id + "approve" ? "Approving…" : "Approve"}
                    </button>
                    <button
                      type="button"
                      disabled={busy === restaurant.id + "reject"}
                      onClick={() => {
                        const reason = window.prompt("Why is this application rejected?");
                        if (reason && reason.trim().length >= 3) {
                          void run(restaurant.id + "reject", () =>
                            adminReject(restaurant.id, reason.trim()),
                          );
                        }
                      }}
                      className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-red-300 hover:text-red-700"
                    >
                      Reject
                    </button>
                  </>
                ) : null}

                {restaurant.status === "approved" ? (
                  <>
                    <button
                      type="button"
                      disabled={busy === restaurant.id + "publish"}
                      onClick={() =>
                        run(restaurant.id + "publish", () => adminPublish(restaurant.id))
                      }
                      className="rounded-full bg-leaf-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-leaf-500 disabled:opacity-60"
                    >
                      {busy === restaurant.id + "publish" ? "Publishing…" : "Publish (go live)"}
                    </button>
                    <button
                      type="button"
                      disabled={busy === restaurant.id + "reject"}
                      onClick={() => {
                        const reason = window.prompt("Why is this vendor being rejected?");
                        if (reason && reason.trim().length >= 3) {
                          void run(restaurant.id + "reject", () =>
                            adminReject(restaurant.id, reason.trim()),
                          );
                        }
                      }}
                      className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-red-300 hover:text-red-700"
                    >
                      Reject
                    </button>
                  </>
                ) : null}

                {restaurant.status === "live" ? (
                  <button
                    type="button"
                    disabled={busy === restaurant.id + "pause"}
                    onClick={() =>
                      run(restaurant.id + "pause", () => adminPause(restaurant.id, true))
                    }
                    className="rounded-full border border-stone-300 px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-red-300 hover:text-red-700"
                  >
                    Pause listing
                  </button>
                ) : null}

                {restaurant.status === "paused" ? (
                  <button
                    type="button"
                    disabled={busy === restaurant.id + "resume"}
                    onClick={() =>
                      run(restaurant.id + "resume", () => adminPause(restaurant.id, false))
                    }
                    className="rounded-full bg-leaf-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-leaf-500 disabled:opacity-60"
                  >
                    Resume listing
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

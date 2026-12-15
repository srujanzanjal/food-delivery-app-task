"use client";

import { usePathname, useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import type { Coordinates, Zone } from "@/lib/api";

type Props = {
  zones: Zone[];
  current: Coordinates | null;
};

export function LocationBar({ zones, current }: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function go(lat: number, lng: number, label: string) {
    const params = new URLSearchParams({ lat: String(lat), lng: String(lng), label });
    startTransition(() => router.push(`${pathname}?${params.toString()}`));
  }

  function useMyLocation() {
    setError(null);
    if (!navigator.geolocation) {
      setError("This browser cannot share a location");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => go(position.coords.latitude, position.coords.longitude, "My location"),
      () => setError("Location permission denied"),
      { timeout: 8000 },
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex items-center gap-2 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-sm shadow-sm">
        <span aria-hidden className="text-ember-600">
          ●
        </span>
        <label htmlFor="zone" className="sr-only">
          Delivery area
        </label>
        <select
          id="zone"
          className="max-w-[15rem] bg-transparent text-sm font-medium text-ink outline-none"
          value={current?.label ?? ""}
          onChange={(event) => {
            const zone = zones.find(
              (candidate) => `${candidate.name}, ${candidate.city}` === event.target.value,
            );
            if (zone) go(zone.center_latitude, zone.center_longitude, `${zone.name}, ${zone.city}`);
          }}
        >
          {current && !zones.some((z) => `${z.name}, ${z.city}` === current.label) ? (
            <option value={current.label}>{current.label}</option>
          ) : null}
          {zones.map((zone) => {
            const label = `${zone.name}, ${zone.city}`;
            return (
              <option key={zone.id} value={label}>
                {label}
              </option>
            );
          })}
        </select>
      </div>

      <button
        type="button"
        onClick={useMyLocation}
        className="rounded-full border border-stone-200 bg-white px-3 py-1.5 text-sm font-medium text-stone-700 shadow-sm transition hover:border-ember-300 hover:text-ember-700"
      >
        Use my location
      </button>

      {pending ? <span className="text-xs text-muted">Updating…</span> : null}
      {error ? <span className="text-xs text-red-600">{error}</span> : null}
    </div>
  );
}

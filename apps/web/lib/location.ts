import type { Coordinates, Zone } from "./api";

export type RawParams = Record<string, string | string[] | undefined>;

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

export function resolveLocation(params: RawParams, zones: Zone[]): Coordinates | null {
  const lat = Number(first(params.lat));
  const lng = Number(first(params.lng));
  if (Number.isFinite(lat) && Number.isFinite(lng) && first(params.lat) && first(params.lng)) {
    return { lat, lng, label: first(params.label) ?? "Selected area" };
  }

  const zone = zones[0];
  if (!zone) return null;
  return {
    lat: zone.center_latitude,
    lng: zone.center_longitude,
    label: `${zone.name}, ${zone.city}`,
  };
}

export function withLocation(path: string, coords: Coordinates | null): string {
  if (!coords) return path;
  const params = new URLSearchParams({
    lat: String(coords.lat),
    lng: String(coords.lng),
    label: coords.label,
  });
  return `${path}?${params.toString()}`;
}

export function locationQuery(coords: Coordinates | null): string {
  if (!coords) return "";
  return new URLSearchParams({
    lat: String(coords.lat),
    lng: String(coords.lng),
    label: coords.label,
  }).toString();
}

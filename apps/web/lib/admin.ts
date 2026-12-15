"use client";

/** Admin console calls: vendors, zones and the rider roster. */

import { api } from "./client";

export type AdminRestaurant = {
  id: string;
  name: string;
  slug: string;
  status: string;
  owner_phone: string | null;
  cuisines: string[];
  address: { line1: string; line2: string | null; city: string; pincode: string };
  fssai_license: string | null;
  zone_id: string | null;
  commission_pct: number;
  menu_item_count: number;
  rejection_reason: string | null;
  created_at: string;
};

export type AdminZone = {
  id: string;
  city: string;
  name: string;
  center_latitude: number;
  center_longitude: number;
  base_delivery_fee_paise: number;
  per_km_fee_paise: number;
  max_delivery_radius_km: number;
  active: boolean;
};

export type AdminRider = {
  rider_id: string;
  name: string | null;
  status: string;
  deliveries_completed: number;
  cash_in_hand_paise: number;
  rating_avg: number;
};

export async function adminRestaurants(status?: string): Promise<AdminRestaurant[]> {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
  return api<AdminRestaurant[]>(`/admin/restaurants${suffix}`);
}

export async function adminApprove(
  id: string,
  payload: { zone_id?: string; commission_pct?: number },
): Promise<void> {
  await api(`/admin/restaurants/${id}/approve`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function adminReject(id: string, reason: string): Promise<void> {
  await api(`/admin/restaurants/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function adminPublish(id: string): Promise<void> {
  await api(`/admin/restaurants/${id}/publish`, { method: "POST", body: "{}" });
}

export async function adminPause(id: string, pause: boolean): Promise<void> {
  await api(`/admin/restaurants/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ pause }),
  });
}

export async function adminZones(): Promise<AdminZone[]> {
  return api<AdminZone[]>("/admin/zones");
}

export async function adminCreateZone(payload: {
  city: string;
  name: string;
  boundary_points: number[][];
  center_latitude: number;
  center_longitude: number;
  base_delivery_fee_paise: number;
  per_km_fee_paise: number;
  max_delivery_radius_km: number;
}): Promise<AdminZone> {
  return api<AdminZone>("/admin/zones", { method: "POST", body: JSON.stringify(payload) });
}

export async function adminPatchZone(
  id: string,
  payload: { active?: boolean; base_delivery_fee_paise?: number; per_km_fee_paise?: number },
): Promise<AdminZone> {
  return api<AdminZone>(`/admin/zones/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
}

export async function adminRiders(): Promise<AdminRider[]> {
  return api<AdminRider[]>("/admin/riders");
}

export async function adminRegisterRider(payload: {
  phone: string;
  name?: string;
}): Promise<AdminRider> {
  return api<AdminRider>("/admin/riders", { method: "POST", body: JSON.stringify(payload) });
}

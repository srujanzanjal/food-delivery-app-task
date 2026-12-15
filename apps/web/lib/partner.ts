"use client";

/** Vendor console calls: shop settings and menu management. */

import { api } from "./client";

export type MenuItemRow = {
  id: string;
  category_id: string;
  name: string;
  description: string | null;
  price_paise: number;
  veg: boolean;
  available: boolean;
};

export type MenuSection = { id: string; name: string; items: MenuItemRow[] };

export type PartnerMenu = {
  categories: { id: string; name: string; sort_order: number; active: boolean }[];
  menu: MenuSection[];
  available_item_count: number;
};

export type PartnerShop = {
  restaurant: {
    id: string;
    name: string;
    slug: string;
    status: string;
    is_open: boolean;
    opens_at: string;
    closes_at: string;
    prep_time_min: number;
    min_order_paise: number;
    packaging_fee_paise: number;
  };
  status: string;
  rejection_reason: string | null;
  can_manage_menu: boolean;
};

export async function getPartnerShop(): Promise<PartnerShop> {
  const body = await api<{
    restaurant: PartnerShop["restaurant"];
    status: string;
    rejection_reason: string | null;
    can_manage_menu: boolean;
  }>("/partner/application");
  return {
    restaurant: body.restaurant,
    status: body.status,
    rejection_reason: body.rejection_reason,
    can_manage_menu: body.can_manage_menu,
  };
}

export async function updatePartnerShop(payload: {
  prep_time_min?: number;
  packaging_fee_paise?: number;
  min_order_paise?: number;
  description?: string;
}): Promise<void> {
  await api("/partner/restaurant", { method: "PATCH", body: JSON.stringify(payload) });
}

export async function setPartnerAvailability(override: boolean | null): Promise<void> {
  await api("/partner/availability", {
    method: "PATCH",
    body: JSON.stringify({ is_open_override: override }),
  });
}

export async function getPartnerMenu(): Promise<PartnerMenu> {
  return api<PartnerMenu>("/partner/menu");
}

export async function addCategory(name: string, sortOrder = 0): Promise<void> {
  await api("/partner/menu/categories", {
    method: "POST",
    body: JSON.stringify({ name, sort_order: sortOrder }),
  });
}

export async function deleteCategory(categoryId: string): Promise<void> {
  await api(`/partner/menu/categories/${categoryId}`, { method: "DELETE" });
}

export async function addMenuItem(payload: {
  category_id: string;
  name: string;
  price_paise: number;
  veg: boolean;
  description?: string;
}): Promise<void> {
  await api("/partner/menu/items", { method: "POST", body: JSON.stringify(payload) });
}

export async function setMenuItemAvailable(itemId: string, available: boolean): Promise<void> {
  await api(`/partner/menu/items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify({ available }),
  });
}

export async function deleteMenuItem(itemId: string): Promise<void> {
  await api(`/partner/menu/items/${itemId}`, { method: "DELETE" });
}

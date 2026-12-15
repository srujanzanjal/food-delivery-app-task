"use client";

/** Cart, order and auth calls plus their types, shared by the shop screens. */

import { api, type Session } from "./client";

export type ChosenOption = { group: string; choice: string; delta_paise: number };

export type CartLine = {
  line_id: string;
  menu_item_id: string;
  name: string;
  unit_price_paise: number;
  quantity: number;
  options: ChosenOption[];
  line_total_paise: number;
  veg: boolean;
  image_key: string | null;
};

export type Breakdown = {
  item_total_paise: number;
  packaging_paise: number;
  delivery_fee_paise: number;
  platform_fee_paise: number;
  food_tax_paise: number;
  fee_tax_paise: number;
  tax_paise: number;
  total_paise: number;
  distance_km: number;
  minimum_order_paise: number;
  shortfall_paise: number;
  meets_minimum: boolean;
};

export type Cart = {
  cart_id: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_slug: string;
  restaurant_is_open: boolean;
  items: CartLine[];
  item_count: number;
  quote: {
    restaurant_id: string;
    restaurant_name: string;
    item_count: number;
    breakdown: Breakdown;
  };
};

export type OrderAddress = {
  label: string;
  line1: string;
  line2: string | null;
  city: string;
  pincode: string;
  latitude: number;
  longitude: number;
  instructions: string | null;
};

export type Order = {
  id: string;
  order_number: string;
  status: string;
  restaurant_id: string;
  restaurant_name: string;
  items: {
    menu_item_id: string;
    name: string;
    unit_price_paise: number;
    quantity: number;
    options: ChosenOption[];
    line_total_paise: number;
    veg: boolean;
  }[];
  pricing: {
    item_total_paise: number;
    packaging_paise: number;
    delivery_fee_paise: number;
    platform_fee_paise: number;
    tax_paise: number;
    total_paise: number;
    distance_km: number;
  };
  address: OrderAddress;
  payment_method: string;
  payment_status: string;
  eta_minutes: number | null;
  timeline: { at: string; event: string; actor: string; note: string | null }[];
  placed_at: string;
  cancel_reason: string | null;
  reject_reason: string | null;
  rider_id: string | null;
  rider_name: string | null;
  delivery_status: string;
  delivery_otp: string | null;
};

export type SavedAddress = {
  id: string;
  label: string;
  line1: string;
  line2: string | null;
  city: string;
  pincode: string;
  latitude: number;
  longitude: number;
  instructions: string | null;
};

export async function fetchCart(locationQuery = ""): Promise<Cart | null> {
  try {
    return await api<Cart>(`/cart${locationQuery}`);
  } catch (error) {
    const code = (error as { code?: string }).code;
    if (code === "CART_NOT_FOUND") return null;
    throw error;
  }
}

export async function addToCart(
  menuItemId: string,
  options: { group: string; choice: string }[],
  locationQuery = "",
  quantity = 1,
): Promise<Cart> {
  return api<Cart>(`/cart/items${locationQuery}`, {
    method: "POST",
    body: JSON.stringify({ menu_item_id: menuItemId, quantity, options }),
  });
}

export async function setLineQuantity(
  lineId: string,
  quantity: number,
  locationQuery = "",
): Promise<Cart> {
  return api<Cart>(`/cart/items/${lineId}${locationQuery}`, {
    method: "PATCH",
    body: JSON.stringify({ quantity }),
  });
}

export async function clearCart(): Promise<void> {
  await api(`/cart`, { method: "DELETE" });
}

export async function requestOtp(phone: string): Promise<{ dev_code: string | null }> {
  return api<{ dev_code: string | null }>("/auth/otp/request", {
    method: "POST",
    body: JSON.stringify({ phone }),
  });
}

export async function verifyOtp(phone: string, code: string): Promise<Session> {
  const body = await api<{
    access_token: string;
    refresh_token: string;
    user: { id: string; phone: string; roles: string[] };
  }>("/auth/otp/verify", {
    method: "POST",
    body: JSON.stringify({ phone, code }),
  });
  return {
    access: body.access_token,
    refresh: body.refresh_token,
    phone: body.user.phone,
    userId: body.user.id,
    roles: body.user.roles,
  };
}

export async function listAddresses(): Promise<SavedAddress[]> {
  return api<SavedAddress[]>("/me/addresses");
}

export async function createAddress(payload: {
  label: string;
  line1: string;
  city: string;
  pincode: string;
  latitude: number;
  longitude: number;
  instructions?: string;
}): Promise<SavedAddress> {
  return api<SavedAddress>("/me/addresses", { method: "POST", body: JSON.stringify(payload) });
}

export async function placeOrder(addressId: string): Promise<Order> {
  return api<Order>("/orders", {
    method: "POST",
    headers: { "Idempotency-Key": crypto.randomUUID() },
    body: JSON.stringify({ address_id: addressId, payment_method: "cod" }),
  });
}

export async function fetchOrder(orderId: string): Promise<Order> {
  return api<Order>(`/orders/${orderId}`);
}

export async function fetchOrders(): Promise<{ orders: Order[]; count: number }> {
  return api<{ orders: Order[]; count: number }>("/orders");
}

export async function cancelOrder(orderId: string, reason: string): Promise<Order> {
  return api<Order>(`/orders/${orderId}/cancel`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

/* ---------- Partner board ---------- */

export type PartnerOrder = Order;

export async function partnerOrders(statuses = "placed,accepted,preparing,ready,dispatched"): Promise<Order[]> {
  const result = await api<{ orders: PartnerOrder[]; count: number }>(
    `/partner/orders?status=${encodeURIComponent(statuses)}`,
  );
  return result.orders;
}

export async function partnerAction(
  orderId: string,
  action: "accept" | "reject" | "preparing" | "ready",
  payload: Record<string, unknown> = {},
): Promise<PartnerOrder> {
  return api<PartnerOrder>(`/partner/orders/${orderId}/${action}`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/* ---------- Rider ---------- */

export type RiderProfile = {
  rider_id: string;
  name: string | null;
  status: string;
  deliveries_completed: number;
  cash_in_hand_paise: number;
  rating_avg: number;
};

export type RiderOffer = {
  delivery_id: string;
  order_id: string;
  order_number: string;
  restaurant_name: string;
  restaurant_address: string;
  drop_address: string;
  item_count: number;
  collect_paise: number;
  distance_km: number;
  rider_fee_paise: number;
  expires_at: string | null;
};

export type RiderFeed = { offers: RiderOffer[]; active: RiderOffer[] };

export async function riderMe(): Promise<RiderProfile> {
  return api<RiderProfile>("/rider/me");
}

export async function riderAvailability(
  online: boolean,
  latitude?: number,
  longitude?: number,
): Promise<RiderProfile> {
  return api<RiderProfile>("/rider/availability", {
    method: "POST",
    body: JSON.stringify({ online, latitude, longitude }),
  });
}

export async function riderOffers(): Promise<RiderFeed> {
  return api<RiderFeed>("/rider/offers");
}

export async function riderAccept(deliveryId: string): Promise<{ delivery_status: string }> {
  return api(`/rider/offers/${deliveryId}/accept`, { method: "POST", body: "{}" });
}

export async function riderAdvance(
  deliveryId: string,
  status: "at_store" | "picked_up" | "reached_customer",
): Promise<{ delivery_status: string; order_status: string }> {
  return api(`/rider/deliveries/${deliveryId}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function riderComplete(
  deliveryId: string,
  otp: string,
): Promise<{ delivery_status: string; order_status: string }> {
  return api(`/rider/deliveries/${deliveryId}/complete`, {
    method: "POST",
    body: JSON.stringify({ otp }),
  });
}

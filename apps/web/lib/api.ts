export type Zone = {
  id: string;
  city: string;
  name: string;
  center_latitude: number;
  center_longitude: number;
  base_delivery_fee_paise: number;
  per_km_fee_paise: number;
  max_delivery_radius_km: number;
};

export type RestaurantCard = {
  id: string;
  name: string;
  slug: string;
  cuisines: string[];
  description: string | null;
  veg_only: boolean;
  rating_avg: number;
  rating_count: number;
  prep_time_min: number;
  min_order_paise: number;
  image_key: string | null;
  is_open: boolean;
  opens_at: string;
  closes_at: string;
  distance_km: number | null;
  eta_min: number | null;
  delivery_fee_paise: number | null;
};

export type Feed = {
  serviceable: boolean;
  zone: Zone | null;
  restaurants: RestaurantCard[];
  count: number;
  total_count: number;
  message: string | null;
};

export type OptionChoice = { name: string; delta_paise: number };

export type OptionGroup = {
  name: string;
  min_select: number;
  max_select: number;
  choices: OptionChoice[];
};

export type MenuItem = {
  id: string;
  category_id: string;
  name: string;
  description: string | null;
  price_paise: number;
  veg: boolean;
  image_key: string | null;
  available: boolean;
  option_groups: OptionGroup[];
};

export type MenuCategory = { id: string; name: string; items: MenuItem[] };

export type RestaurantDetail = {
  restaurant: RestaurantCard;
  address: { line1: string; line2: string | null; city: string; pincode: string };
  categories: MenuCategory[];
  item_count: number;
};

export type DishHit = {
  id: string;
  name: string;
  price_paise: number;
  veg: boolean;
  available: boolean;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_slug: string;
};

export type SearchResult = {
  query: string;
  restaurants: RestaurantCard[];
  dishes: DishHit[];
};

export type CuisineCount = { name: string; restaurant_count: number };

export type Coordinates = { lat: number; lng: number; label: string };

const API_BASE = process.env.API_BASE ?? "http://127.0.0.1:8000";
const PREFIX = "/api/v1";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${PREFIX}${path}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`API ${path} failed with ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchZones(): Promise<Zone[]> {
  return getJson<Zone[]>("/serviceability/zones");
}

export async function fetchFeed(
  coords: Coordinates,
  filters: { cuisine?: string; veg?: boolean; sort?: string } = {},
): Promise<Feed> {
  const params = new URLSearchParams({
    lat: String(coords.lat),
    lng: String(coords.lng),
  });
  if (filters.cuisine) params.set("cuisine", filters.cuisine);
  if (filters.veg) params.set("veg", "true");
  if (filters.sort) params.set("sort", filters.sort);
  return getJson<Feed>(`/restaurants?${params.toString()}`);
}

export async function fetchRestaurant(
  slug: string,
  coords?: Coordinates | null,
): Promise<RestaurantDetail | null> {
  const params = new URLSearchParams();
  if (coords) {
    params.set("lat", String(coords.lat));
    params.set("lng", String(coords.lng));
  }
  const suffix = params.toString() ? `?${params.toString()}` : "";
  try {
    return await getJson<RestaurantDetail>(`/restaurants/${slug}${suffix}`);
  } catch {
    return null;
  }
}

export async function fetchSearch(query: string, coords: Coordinates): Promise<SearchResult> {
  const params = new URLSearchParams({
    q: query,
    lat: String(coords.lat),
    lng: String(coords.lng),
  });
  return getJson<SearchResult>(`/search?${params.toString()}`);
}

export async function fetchCuisines(): Promise<CuisineCount[]> {
  return getJson<CuisineCount[]>("/cuisines");
}

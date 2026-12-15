import Link from "next/link";

import { RestaurantCardView } from "@/components/RestaurantCardView";
import { fetchSearch, fetchZones } from "@/lib/api";
import { money } from "@/lib/format";
import { locationQuery, resolveLocation, type RawParams } from "@/lib/location";

export const dynamic = "force-dynamic";

type PageProps = { searchParams: Promise<RawParams> };

export default async function SearchPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const query = typeof params.q === "string" ? params.q.trim() : "";

  const zones = await fetchZones().catch(() => []);
  const coords = resolveLocation(params, zones);

  if (!coords) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
        <p className="font-medium">Search needs a delivery location</p>
        <Link href="/" className="mt-2 inline-block text-sm font-medium text-ember-700 hover:underline">
          Choose an area
        </Link>
      </div>
    );
  }

  if (query.length < 2) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
        <p className="font-medium">Type at least two characters</p>
        <p className="mt-2 text-sm text-muted">Try a dish like biryani or a restaurant name.</p>
      </div>
    );
  }

  const results = await fetchSearch(query, coords);
  const empty = results.restaurants.length === 0 && results.dishes.length === 0;

  return (
    <div className="space-y-8">
      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-ember-700">Results for</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">“{results.query}”</h1>
        <p className="mt-1 text-sm text-muted">
          Near {coords.label} · {results.restaurants.length}{" "}
          {results.restaurants.length === 1 ? "restaurant" : "restaurants"}, {results.dishes.length}{" "}
          {results.dishes.length === 1 ? "dish" : "dishes"}
        </p>
      </div>

      {empty ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">Nothing matched “{results.query}”</p>
          <Link href="/" className="mt-2 inline-block text-sm font-medium text-ember-700 hover:underline">
            Back to the feed
          </Link>
        </div>
      ) : null}

      {results.restaurants.length > 0 ? (
        <section>
          <h2 className="section-title">Restaurants</h2>
          <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {results.restaurants.map((card) => (
              <RestaurantCardView key={card.id} card={card} coords={coords} />
            ))}
          </div>
        </section>
      ) : null}

      {results.dishes.length > 0 ? (
        <section>
          <h2 className="section-title">Dishes</h2>
          <ul className="mt-3 divide-y divide-stone-200 overflow-hidden rounded-2xl border border-stone-200 bg-white">
            {results.dishes.map((dish) => {
              const locationSuffix = locationQuery(coords);
              const href = locationSuffix
                ? `/r/${dish.restaurant_slug}?${locationSuffix}`
                : `/r/${dish.restaurant_slug}`;
              return (
                <li key={dish.id}>
                  <Link href={href} className="flex items-center gap-3 px-4 py-3 hover:bg-ember-50/50">
                    <span
                      aria-hidden
                      className={`h-3 w-3 shrink-0 rounded-full border ${
                        dish.veg ? "border-leaf-600 bg-leaf-600" : "border-red-600 bg-red-600"
                      }`}
                    />
                    <span className="flex-1">
                      <span className="block text-sm font-medium text-ink">{dish.name}</span>
                      <span className="block text-xs text-muted">{dish.restaurant_name}</span>
                    </span>
                    <span className="text-sm font-medium text-ink">{money(dish.price_paise)}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

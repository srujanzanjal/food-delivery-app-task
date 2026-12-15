import Link from "next/link";

import { CuisineRail } from "@/components/CuisineRail";
import { LocationBar } from "@/components/LocationBar";
import { RestaurantCardView } from "@/components/RestaurantCardView";
import { fetchCuisines, fetchFeed, fetchZones } from "@/lib/api";
import { locationQuery, resolveLocation, type RawParams } from "@/lib/location";

export const dynamic = "force-dynamic";

type PageProps = { searchParams: Promise<RawParams> };

export default async function HomePage({ searchParams }: PageProps) {
  const params = await searchParams;
  const zones = await fetchZones().catch(() => []);
  const coords = resolveLocation(params, zones);

  if (!coords) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
        <h1 className="text-xl font-semibold">No delivery zones are live yet</h1>
        <p className="mt-2 text-sm text-muted">
          An admin can create one from the API at <code>/api/v1/admin/zones</code>.
        </p>
      </div>
    );
  }

  const cuisineFilter = typeof params.cuisine === "string" ? params.cuisine : undefined;
  const veg = params.veg === "true";
  const sort = typeof params.sort === "string" ? params.sort : "distance";

  const filtered = Boolean(cuisineFilter || veg || sort !== "distance");

  const [feed, cuisines] = await Promise.all([
    fetchFeed(coords, { cuisine: cuisineFilter, veg, sort }),
    fetchCuisines().catch(() => []),
  ]);

  const totalLabel = `${feed.total_count} kitchen${feed.total_count === 1 ? "" : "s"}`;
  const query = locationQuery(coords);
  const filterHref = (overrides: Record<string, string | undefined>) => {
    const next = new URLSearchParams(query);
    for (const [key, value] of Object.entries(overrides)) {
      if (value === undefined) next.delete(key);
      else next.set(key, value);
    }
    return `/?${next.toString()}`;
  };

  return (
    <div className="space-y-2">
      <section className="rounded-3xl border border-stone-200/80 bg-gradient-to-br from-white to-ember-50 p-6 shadow-card">
        <p className="text-xs font-semibold uppercase tracking-widest text-ember-700">
          Delivering to
        </p>
        <div className="mt-2 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              {coords.label}
            </h1>
            <p className="mt-1 text-sm text-muted">
              {feed.serviceable
                ? filtered
                  ? `${feed.count} of ${totalLabel} matches this filter`
                  : `${feed.count} kitchen${feed.count === 1 ? "" : "s"} serving this area right now`
                : (feed.message ?? "We do not deliver here yet")}
            </p>
          </div>
          <LocationBar zones={zones} current={coords} />
        </div>
      </section>

      {feed.serviceable ? (
        <>
          <CuisineRail cuisines={cuisines} coords={coords} active={cuisineFilter} />

          <section className="flex flex-wrap items-center gap-2 pt-4">
            <Link
              href={filterHref({ veg: veg ? undefined : "true" })}
              className={`chip ${veg ? "chip-active" : ""}`}
            >
              Pure veg only
            </Link>
            <Link
              href={filterHref({ sort: sort === "rating" ? undefined : "rating" })}
              className={`chip ${sort === "rating" ? "chip-active" : ""}`}
            >
              Top rated
            </Link>
            <Link
              href={filterHref({ sort: sort === "eta" ? undefined : "eta" })}
              className={`chip ${sort === "eta" ? "chip-active" : ""}`}
            >
              Fastest first
            </Link>
          </section>

          {feed.restaurants.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
              <p className="font-medium">Nothing matches those filters</p>
              <Link
                href={filterHref({ veg: undefined, sort: undefined, cuisine: undefined })}
                className="mt-2 inline-block text-sm font-medium text-ember-700 hover:underline"
              >
                Clear filters
              </Link>
            </div>
          ) : (
            <section className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {feed.restaurants.map((card) => (
                <RestaurantCardView key={card.id} card={card} coords={coords} />
              ))}
            </section>
          )}
        </>
      ) : (
        <div className="mt-6 rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">Not here yet</p>
          <p className="mt-2 text-sm text-muted">
            Pick another area above, or the closest zone from the list.
          </p>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {zones.map((zone) => (
              <Link
                key={zone.id}
                href={`/?lat=${zone.center_latitude}&lng=${zone.center_longitude}&label=${encodeURIComponent(
                  `${zone.name}, ${zone.city}`,
                )}`}
                className="chip hover:border-ember-300"
              >
                {zone.name}, {zone.city}
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

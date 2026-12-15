import Link from "next/link";

import type { Coordinates, CuisineCount } from "@/lib/api";
import { locationQuery } from "@/lib/location";

export function CuisineRail({
  cuisines,
  coords,
  active,
}: {
  cuisines: CuisineCount[];
  coords: Coordinates | null;
  active?: string;
}) {
  if (cuisines.length === 0) return null;

  const query = locationQuery(coords);
  const hrefFor = (cuisine?: string) => {
    const params = new URLSearchParams(query);
    if (cuisine) params.set("cuisine", cuisine);
    const suffix = params.toString();
    return suffix ? `/?${suffix}` : "/";
  };

  return (
    <section className="mt-6">
      <div className="flex items-center justify-between">
        <h2 className="section-title">What are you craving?</h2>
        {active ? (
          <Link href={hrefFor()} className="text-sm font-medium text-ember-700 hover:underline">
            Clear
          </Link>
        ) : null}
      </div>
      <div className="mt-3 flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden md:flex-wrap md:overflow-visible">
        {cuisines.map((cuisine) => {
          const isActive = active?.toLowerCase() === cuisine.name.toLowerCase();
          return (
            <Link
              key={cuisine.name}
              href={hrefFor(cuisine.name)}
              className={`chip shrink-0 ${isActive ? "chip-active" : "hover:border-ember-300"}`}
            >
              {cuisine.name}
              <span className="text-[10px] text-stone-400">{cuisine.restaurant_count}</span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

import Link from "next/link";

import type { Coordinates, RestaurantCard } from "@/lib/api";
import { distance, imageUrl, initials, money, rating, tint } from "@/lib/format";
import { locationQuery } from "@/lib/location";

export function RestaurantCardView({
  card,
  coords,
}: {
  card: RestaurantCard;
  coords: Coordinates | null;
}) {
  const query = locationQuery(coords);
  const href = query ? `/r/${card.slug}?${query}` : `/r/${card.slug}`;

  return (
    <Link
      href={href}
      className="group flex flex-col overflow-hidden rounded-2xl border border-stone-200/80 bg-white shadow-card transition hover:-translate-y-0.5 hover:border-ember-200"
    >
      <div
        className={`relative flex h-32 items-center justify-center overflow-hidden bg-gradient-to-br ${tint(card.name)}`}
      >
        {imageUrl(card.image_key) ? (
          <img
            src={imageUrl(card.image_key) as string}
            alt=""
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
          />
        ) : (
          <span className="text-3xl font-bold text-white/90 drop-shadow-sm">
            {initials(card.name)}
          </span>
        )}
        {card.is_open ? null : (
          <span className="absolute inset-x-0 bottom-0 bg-ink/75 py-1.5 text-center text-xs font-semibold uppercase tracking-wide text-white">
            Closed · opens {card.opens_at}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-base font-semibold leading-tight text-ink group-hover:text-ember-700">
            {card.name}
          </h3>
          <span className="flex shrink-0 items-center gap-1 rounded-lg bg-leaf-500 px-2 py-0.5 text-xs font-bold text-white">
            ★ {rating(card.rating_avg)}
          </span>
        </div>

        <p className="line-clamp-1 text-sm text-muted">{card.cuisines.join(" · ")}</p>

        <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 pt-1 text-xs text-stone-600">
          <span>{card.eta_min ? `${card.eta_min} min` : `${card.prep_time_min} min prep`}</span>
          {card.distance_km !== null ? <span>{distance(card.distance_km)}</span> : null}
          <span>{card.delivery_fee_paise === 0 ? "Free delivery" : money(card.delivery_fee_paise)}</span>
          {card.veg_only ? (
            <span className="rounded border border-leaf-600 px-1 text-[10px] font-bold text-leaf-600">
              PURE VEG
            </span>
          ) : null}
        </div>
      </div>
    </Link>
  );
}

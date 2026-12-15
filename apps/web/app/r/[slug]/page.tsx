import Link from "next/link";
import { notFound } from "next/navigation";

import { AddToCartButton } from "@/components/AddToCartButton";
import { fetchRestaurant } from "@/lib/api";
import { distance, imageUrl, money, rating, tint } from "@/lib/format";
import { locationQuery, resolveLocation, type RawParams } from "@/lib/location";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ slug: string }>;
  searchParams: Promise<RawParams>;
};

export default async function RestaurantPage({ params, searchParams }: PageProps) {
  const { slug } = await params;
  const searchParamsValue = await searchParams;
  const coords = resolveLocation(searchParamsValue, []);
  const detail = await fetchRestaurant(slug, coords);

  if (!detail) notFound();

  const { restaurant, categories, address, item_count } = detail;
  const query = locationQuery(coords);
  const backHref = query ? `/?${query}` : "/";

  return (
    <div className="space-y-6">
      <Link href={backHref} className="inline-flex text-sm font-medium text-ember-700 hover:underline">
        ← Back to restaurants
      </Link>

      <section className="overflow-hidden rounded-3xl border border-stone-200/80 bg-white shadow-card">
        {imageUrl(restaurant.image_key) ? (
          <div className="relative h-44 w-full sm:h-56">
            <img
              src={imageUrl(restaurant.image_key) as string}
              alt={`${restaurant.name} cover`}
              className="h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-ink/40 via-ink/5 to-transparent" />
          </div>
        ) : (
          <div className={`h-24 w-full bg-gradient-to-br ${tint(restaurant.name)}`} />
        )}
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-stone-100 p-6">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{restaurant.name}</h1>
            <p className="mt-1 text-sm text-muted">
              {restaurant.cuisines.join(" · ")} · {address.line1}, {address.city}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="flex items-center gap-1 rounded-lg bg-leaf-500 px-2 py-1 text-xs font-bold text-white">
                ★ {rating(restaurant.rating_avg)}
              </span>
              <span className="chip">{restaurant.rating_count} ratings</span>
              <span className="chip">{restaurant.prep_time_min} min prep</span>
              {restaurant.eta_min ? <span className="chip">{restaurant.eta_min} min delivery</span> : null}
              {restaurant.distance_km !== null ? (
                <span className="chip">{distance(restaurant.distance_km)} away</span>
              ) : null}
              <span className="chip">
                {restaurant.delivery_fee_paise === 0
                  ? "Free delivery"
                  : `${money(restaurant.delivery_fee_paise)} delivery`}
              </span>
              <span className="chip">Min order {money(restaurant.min_order_paise)}</span>
            </div>
          </div>

          <div
            className={`rounded-2xl px-4 py-2 text-sm font-semibold ${
              restaurant.is_open
                ? "bg-leaf-500/10 text-leaf-600"
                : "bg-stone-100 text-stone-600"
            }`}
          >
            {restaurant.is_open
              ? `Open now · till ${restaurant.closes_at}`
              : `Closed · opens ${restaurant.opens_at}`}
          </div>
        </div>

        {restaurant.description ? (
          <p className="px-6 py-4 text-sm text-stone-700">{restaurant.description}</p>
        ) : null}
      </section>

      <div className="rounded-2xl border border-ember-200 bg-ember-50 px-4 py-3 text-sm text-ember-700">
        Cash on delivery right now. Card and UPI payments arrive with the gateway build.
      </div>

      {categories.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-medium">This kitchen has not published a menu yet</p>
          <p className="mt-2 text-sm text-muted">Check back later.</p>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[180px_1fr]">
          <nav className="hidden lg:block">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
              {item_count} items
            </p>
            <ul className="space-y-1 border-l border-stone-200 pl-3">
              {categories.map((category) => (
                <li key={category.id}>
                  <a
                    href={`#${category.id}`}
                    className="block py-1 text-sm text-stone-600 hover:text-ember-700"
                  >
                    {category.name}
                    <span className="ml-1 text-xs text-stone-400">{category.items.length}</span>
                  </a>
                </li>
              ))}
            </ul>
          </nav>

          <div className="space-y-8">
            {categories.map((category) => (
              <section key={category.id} id={category.id} className="scroll-mt-24">
                <h2 className="section-title border-b border-stone-200 pb-2">{category.name}</h2>
                <ul className="divide-y divide-stone-100">
                  {category.items.map((item) => (
                    <li key={item.id} className="flex gap-4 py-4">
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span
                            aria-label={item.veg ? "Vegetarian" : "Non vegetarian"}
                            className={`grid h-4 w-4 shrink-0 place-items-center rounded-sm border ${
                              item.veg ? "border-leaf-600" : "border-red-600"
                            }`}
                          >
                            <span
                              className={`h-2 w-2 rounded-full ${
                                item.veg ? "bg-leaf-600" : "bg-red-600"
                              }`}
                            />
                          </span>
                          <h3 className="font-medium text-ink">{item.name}</h3>
                          {item.available ? null : (
                            <span className="chip border-stone-200 text-stone-500">
                              Sold out
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-sm font-medium text-ink">{money(item.price_paise)}</p>
                        {item.description ? (
                          <p className="mt-1 max-w-xl text-sm text-muted">{item.description}</p>
                        ) : null}
                        {item.option_groups.length > 0 ? (
                          <p className="mt-1 text-xs text-stone-500">
                            {item.option_groups
                              .map(
                                (group) =>
                                  `${group.name}: ${group.choices
                                    .map((choice) =>
                                      choice.delta_paise === 0
                                        ? choice.name
                                        : `${choice.name} ${choice.delta_paise > 0 ? "+" : "−"}${money(
                                            Math.abs(choice.delta_paise),
                                          )}`,
                                    )
                                    .join(" / ")}`,
                              )
                              .join(" · ")}
                          </p>
                        ) : null}
                      </div>
                      <div className="flex shrink-0 flex-col items-end gap-2">
                        {imageUrl(item.image_key) ? (
                          <img
                            src={imageUrl(item.image_key) as string}
                            alt=""
                            loading="lazy"
                            className="h-20 w-24 rounded-xl object-cover ring-1 ring-stone-200"
                          />
                        ) : null}
                        <AddToCartButton
                          menuItemId={item.id}
                          name={item.name}
                          pricePaise={item.price_paise}
                          optionGroups={item.option_groups}
                          available={item.available}
                          closed={!restaurant.is_open}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

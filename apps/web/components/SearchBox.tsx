"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

export function SearchBox() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [value, setValue] = useState(searchParams.get("q") ?? "");

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = value.trim();
    if (query.length < 2) return;

    const params = new URLSearchParams({ q: query });
    const lat = searchParams.get("lat");
    const lng = searchParams.get("lng");
    const label = searchParams.get("label");
    if (lat && lng) {
      params.set("lat", lat);
      params.set("lng", lng);
      if (label) params.set("label", label);
    }
    router.push(`/search?${params.toString()}`);
  }

  return (
    <form onSubmit={submit} className="w-full">
      <label className="sr-only" htmlFor="site-search">
        Search restaurants or dishes
      </label>
      <input
        id="site-search"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder="Search biryani, dosa, a restaurant…"
        className="w-full rounded-full border border-stone-200 bg-white px-4 py-2.5 text-sm text-ink shadow-sm outline-none transition placeholder:text-stone-400 focus:border-ember-500 focus:ring-2 focus:ring-ember-100"
      />
    </form>
  );
}

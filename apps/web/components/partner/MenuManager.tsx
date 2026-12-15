"use client";

import { useCallback, useEffect, useState } from "react";

import { money } from "@/lib/format";
import {
  type PartnerMenu,
  addCategory,
  addMenuItem,
  deleteCategory,
  deleteMenuItem,
  getPartnerMenu,
  setMenuItemAvailable,
} from "@/lib/partner";

export function MenuManager() {
  const [menu, setMenu] = useState<PartnerMenu | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [categoryName, setCategoryName] = useState("");
  const [draft, setDraft] = useState({
    category_id: "",
    name: "",
    price: "",
    veg: true,
  });

  const load = useCallback(async () => {
    try {
      const next = await getPartnerMenu();
      setMenu(next);
      setDraft((current) => ({
        ...current,
        category_id: current.category_id || (next.categories[0]?.id ?? ""),
      }));
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load the menu");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function guard(action: () => Promise<unknown>, success?: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      await load();
      if (success) setNotice(success);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That did not work");
    } finally {
      setBusy(false);
    }
  }

  if (!menu) {
    return error ? (
      <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
    ) : (
      <p className="py-10 text-center text-sm text-muted">Loading the menu…</p>
    );
  }

  const pricePaise = Math.round(Number(draft.price) * 100);

  return (
    <div className="space-y-6">
      {error ? <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
      {notice ? (
        <p className="rounded-xl bg-leaf-500/10 px-3 py-2 text-sm text-leaf-600">{notice}</p>
      ) : null}

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="font-semibold">Add a dish</h2>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <select
            value={draft.category_id}
            onChange={(event) => setDraft({ ...draft, category_id: event.target.value })}
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          >
            {menu.categories.length === 0 ? <option value="">Add a category first</option> : null}
            {menu.categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
          <input
            value={draft.name}
            onChange={(event) => setDraft({ ...draft, name: event.target.value })}
            placeholder="Dish name"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <input
            value={draft.price}
            onChange={(event) => setDraft({ ...draft, price: event.target.value })}
            inputMode="decimal"
            placeholder="Price in rupees, e.g. 280"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <label className="flex items-center gap-2 text-sm text-stone-700">
            <input
              type="checkbox"
              checked={draft.veg}
              onChange={(event) => setDraft({ ...draft, veg: event.target.checked })}
              className="accent-[#16a34a]"
            />
            Vegetarian
          </label>
          <button
            type="button"
            disabled={busy || !draft.category_id || draft.name.trim().length < 2 || pricePaise < 100}
            onClick={() =>
              guard(
                () =>
                  addMenuItem({
                    category_id: draft.category_id,
                    name: draft.name.trim(),
                    price_paise: pricePaise,
                    veg: draft.veg,
                  }),
                `${draft.name.trim()} added.`,
              ).then(() => setDraft({ ...draft, name: "", price: "" }))
            }
            className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300 sm:col-span-2"
          >
            {busy ? "Saving…" : "Add to menu"}
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="font-semibold">Menu sections</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            value={categoryName}
            onChange={(event) => setCategoryName(event.target.value)}
            placeholder="New section, e.g. Desserts"
            className="flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            disabled={busy || categoryName.trim().length < 2}
            onClick={() =>
              guard(() => addCategory(categoryName.trim()), "Section added.").then(() =>
                setCategoryName(""),
              )
            }
            className="rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-white disabled:bg-stone-300"
          >
            Add section
          </button>
        </div>

        <div className="mt-5 space-y-5">
          {menu.menu.length === 0 ? (
            <p className="text-sm text-muted">No sections yet. Add one, then add dishes to it.</p>
          ) : null}
          {menu.menu.map((section) => (
            <div key={section.id}>
              <div className="flex items-center justify-between border-b border-stone-200 pb-1">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-stone-500">
                  {section.name}
                </h3>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    if (window.confirm(`Delete the "${section.name}" section?`)) {
                      void guard(() => deleteCategory(section.id));
                    }
                  }}
                  className="text-xs font-medium text-stone-400 hover:text-red-600"
                >
                  Delete section
                </button>
              </div>
              <ul className="divide-y divide-stone-100">
                {section.items.map((item) => (
                  <li key={item.id} className="flex items-center gap-3 py-2.5 text-sm">
                    <span
                      aria-hidden
                      className={`h-3 w-3 shrink-0 rounded-full border ${
                        item.veg ? "border-leaf-600 bg-leaf-600" : "border-red-600 bg-red-600"
                      }`}
                    />
                    <span className="flex-1">
                      <span className="font-medium">{item.name}</span>
                      <span className="ml-2 text-stone-500">{money(item.price_paise)}</span>
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => guard(() => setMenuItemAvailable(item.id, !item.available))}
                      className={`rounded-full px-3 py-1 text-xs font-medium ${
                        item.available
                          ? "bg-leaf-500/10 text-leaf-600"
                          : "bg-stone-100 text-stone-500"
                      }`}
                    >
                      {item.available ? "Available" : "Sold out"}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => guard(() => deleteMenuItem(item.id))}
                      className="text-xs font-medium text-stone-400 hover:text-red-600"
                    >
                      Remove
                    </button>
                  </li>
                ))}
                {section.items.length === 0 ? (
                  <li className="py-2 text-xs text-muted">No dishes in this section yet.</li>
                ) : null}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

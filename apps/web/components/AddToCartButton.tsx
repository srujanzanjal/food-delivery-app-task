"use client";

import Link from "next/link";
import { useState } from "react";

import { api, queryForLocation } from "@/lib/client";
import { money } from "@/lib/format";
import { addToCart } from "@/lib/shop";

type OptionChoice = { name: string; delta_paise: number };
type OptionGroup = {
  name: string;
  min_select: number;
  max_select: number;
  choices: OptionChoice[];
};

type Props = {
  menuItemId: string;
  name: string;
  pricePaise: number;
  optionGroups: OptionGroup[];
  available: boolean;
};

export function AddToCartButton({ menuItemId, name, pricePaise, optionGroups, available }: Props) {
  const [open, setOpen] = useState(false);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [state, setState] = useState<"idle" | "adding" | "added">("idle");
  const [error, setError] = useState<string | null>(null);

  const chosen = Object.entries(picks).map(([group, choice]) => ({ group, choice }));
  const unitPrice =
    pricePaise +
    optionGroups
      .flatMap((group) => group.choices)
      .filter((choice) => chosen.some((pick) => pick.choice === choice.name))
      .reduce((sum, choice) => sum + choice.delta_paise, 0);

  const missingRequired = optionGroups.some(
    (group) => group.min_select > 0 && !picks[group.name],
  );

  async function submit() {
    if (optionGroups.length > 0 && !open) {
      setOpen(true);
      return;
    }
    if (missingRequired) {
      setError("Choose an option first");
      return;
    }

    setState("adding");
    setError(null);
    try {
      await addToCart(menuItemId, chosen, queryForLocation());
      setState("added");
      setOpen(false);
    } catch (failure) {
      const typed = failure as { message?: string };
      setError(typed.message ?? "Could not add this dish");
      setState("idle");
    }
  }

  if (!available) {
    return <span className="text-xs font-medium text-stone-400">Sold out</span>;
  }

  return (
    <div className="w-full sm:w-auto">
      {open && optionGroups.length > 0 ? (
        <div className="mb-2 space-y-2 rounded-xl border border-stone-200 bg-stone-50 p-3">
          {optionGroups.map((group) => (
            <fieldset key={group.name}>
              <legend className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                {group.name}
                {group.min_select > 0 ? " · required" : ""}
              </legend>
              <div className="mt-1 space-y-1">
                {group.choices.map((choice) => (
                  <label
                    key={choice.name}
                    className="flex cursor-pointer items-center gap-2 text-sm text-stone-700"
                  >
                    <input
                      type="radio"
                      name={`${menuItemId}-${group.name}`}
                      checked={picks[group.name] === choice.name}
                      onChange={() =>
                        setPicks((current) => ({ ...current, [group.name]: choice.name }))
                      }
                      className="accent-[#ea580c]"
                    />
                    <span>{choice.name}</span>
                    {choice.delta_paise !== 0 ? (
                      <span className="text-xs text-stone-500">
                        {choice.delta_paise > 0 ? "+" : "−"}
                        {money(Math.abs(choice.delta_paise))}
                      </span>
                    ) : null}
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          <p className="text-xs text-stone-500">One {name} · {money(unitPrice)}</p>
        </div>
      ) : null}

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={submit}
          disabled={state === "adding"}
          className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white shadow-sm transition hover:bg-ember-700 disabled:opacity-60"
        >
          {state === "adding" ? "Adding…" : open ? `Add · ${money(unitPrice)}` : "Add"}
        </button>
        {state === "added" ? (
          <Link href="/cart" className="text-sm font-medium text-ember-700 hover:underline">
            Added · view cart
          </Link>
        ) : null}
      </div>

      {error ? <p className="mt-1 text-xs text-red-600">{error}</p> : null}
    </div>
  );
}

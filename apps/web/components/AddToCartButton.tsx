"use client";

import Link from "next/link";
import { useState } from "react";

import { queryForLocation } from "@/lib/client";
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
  closed?: boolean;
};

export function AddToCartButton({
  menuItemId,
  name,
  pricePaise,
  optionGroups,
  available,
  closed = false,
}: Props) {
  const [open, setOpen] = useState(false);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [quantity, setQuantity] = useState(1);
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
      await addToCart(menuItemId, chosen, queryForLocation(), quantity);
      window.dispatchEvent(new Event("fd:cart-updated"));
      setState("added");
      setOpen(false);
    } catch (failure) {
      const typed = failure as { message?: string };
      setError(typed.message ?? "Could not add this dish");
      setState("idle");
    }
  }

  if (closed) {
    return <span className="text-xs font-medium text-stone-400">Closed now</span>;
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
          <p className="text-xs text-stone-500">
            {quantity} × {name} · {money(unitPrice * quantity)}
          </p>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center rounded-full border border-stone-300 bg-white">
          <button
            type="button"
            aria-label={`One less ${name}`}
            onClick={() => setQuantity((value) => Math.max(1, value - 1))}
            disabled={quantity <= 1}
            className="px-2.5 py-1 text-sm text-stone-600 hover:text-ember-700 disabled:opacity-40"
          >
            −
          </button>
          <span className="min-w-5 text-center text-sm font-medium">{quantity}</span>
          <button
            type="button"
            aria-label={`One more ${name}`}
            onClick={() => setQuantity((value) => Math.min(20, value + 1))}
            disabled={quantity >= 20}
            className="px-2.5 py-1 text-sm text-stone-600 hover:text-ember-700 disabled:opacity-40"
          >
            +
          </button>
        </div>

        <button
          type="button"
          onClick={submit}
          disabled={state === "adding"}
          className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white shadow-sm transition hover:bg-ember-700 disabled:opacity-60"
        >
          {state === "adding"
            ? "Adding…"
            : open
              ? `Add · ${money(unitPrice * quantity)}`
              : "Add"}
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

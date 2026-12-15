"use client";

import { useCallback, useEffect, useState } from "react";

import { PhoneLogin } from "@/components/PhoneLogin";
import { loadSession, logout, type Session } from "@/lib/client";
import { money } from "@/lib/format";
import {
  type RiderFeed,
  type RiderProfile,
  riderAccept,
  riderAdvance,
  riderAvailability,
  riderComplete,
  riderMe,
  riderOffers,
} from "@/lib/shop";

// Baner, the seeded delivery zone, used when the browser has no location.
const FALLBACK = { latitude: 18.5599, longitude: 73.7811 };

export default function RiderPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [profile, setProfile] = useState<RiderProfile | null>(null);
  const [feed, setFeed] = useState<RiderFeed>({ offers: [], active: [] });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [otp, setOtp] = useState<Record<string, string>>({});

  useEffect(() => {
    setSession(loadSession());
    setReady(true);
  }, []);

  const load = useCallback(async () => {
    if (!loadSession()) return;
    try {
      setProfile(await riderMe());
      setFeed(await riderOffers());
      setError(null);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not load your runs");
    }
  }, []);

  useEffect(() => {
    if (!session) return;
    void load();
    const timer = setInterval(() => void load(), 6000);
    return () => clearInterval(timer);
  }, [session, load]);

  async function toggleOnline() {
    if (!profile) return;
    setBusy("online");
    try {
      if (profile.status === "offline") {
        const position = await new Promise<{ latitude: number; longitude: number }>((resolve) => {
          if (!navigator.geolocation) return resolve(FALLBACK);
          navigator.geolocation.getCurrentPosition(
            (pos) => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
            () => resolve(FALLBACK),
            { timeout: 5000 },
          );
        });
        await riderAvailability(true, position.latitude, position.longitude);
      } else {
        await riderAvailability(false);
      }
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not change availability");
    } finally {
      setBusy(null);
    }
  }

  async function run(deliveryId: string, action: () => Promise<unknown>, key: string) {
    setBusy(key);
    setError(null);
    try {
      await action();
      await load();
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That step did not go through");
    } finally {
      setBusy(null);
    }
  }

  if (!ready) return null;

  if (!session) {
    return (
      <PhoneLogin
        title="Rider app"
        hint="Sign in with your rider phone number to see delivery offers."
        onDone={setSession}
        demoAccounts={[{ label: "Rider · Ravi", phone: "9000000030" }]}
      />
    );
  }

  if (session.roles && !session.roles.includes("rider")) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-card">
        <h1 className="font-semibold">This account is not a rider</h1>
        <p className="mt-2 text-sm text-muted">
          Signed in as {session.phone}. Ask an admin to add this number to the rider roster.
        </p>
        <button
          type="button"
          onClick={async () => {
            await logout();
            setSession(null);
          }}
          className="mt-4 text-sm font-medium text-ember-700 hover:underline"
        >
          Sign out & switch account
        </button>
      </div>
    );
  }

  const offline = profile?.status === "offline";

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-stone-200/80 bg-white p-5 shadow-card">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Rider app</h1>
          <p className="text-sm text-muted">
            {profile?.name ?? session.phone} · {profile?.deliveries_completed ?? 0} delivered ·{" "}
            {money(profile?.cash_in_hand_paise ?? 0)} cash in hand
          </p>
        </div>
        <button
          type="button"
          onClick={toggleOnline}
          disabled={busy === "online" || profile?.status === "on_delivery"}
          className={`rounded-full px-4 py-2 text-sm font-semibold text-white transition disabled:opacity-60 ${
            offline ? "bg-leaf-600 hover:bg-leaf-500" : "bg-stone-500 hover:bg-stone-600"
          }`}
        >
          {busy === "online"
            ? "Updating…"
            : offline
              ? "Go online"
              : profile?.status === "on_delivery"
                ? "On a delivery"
                : "Go offline"}
        </button>
      </section>

      {error ? (
        <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      ) : null}

      {feed.active.length > 0 ? (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Active run</h2>
          {feed.active.map((active) => (
            <article key={active.delivery_id} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-card">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">{active.order_number}</p>
                  <p className="text-sm text-stone-600">Pick up: {active.restaurant_name}</p>
                  <p className="text-sm text-stone-600">Drop: {active.drop_address}</p>
                </div>
                <div className="text-right text-sm">
                  <p className="font-semibold">Collect {money(active.collect_paise)}</p>
                  <p className="text-xs text-muted">You earn {money(active.rider_fee_paise)}</p>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => run(active.delivery_id, () => riderAdvance(active.delivery_id, "at_store"), active.delivery_id + "at_store")}
                  disabled={busy === active.delivery_id + "at_store"}
                  className="rounded-full border border-stone-300 px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-ember-300"
                >
                  At the store
                </button>
                <button
                  type="button"
                  onClick={() => run(active.delivery_id, () => riderAdvance(active.delivery_id, "picked_up"), active.delivery_id + "picked_up")}
                  disabled={busy === active.delivery_id + "picked_up"}
                  className="rounded-full border border-stone-300 px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-ember-300"
                >
                  Picked up
                </button>
                <button
                  type="button"
                  onClick={() => run(active.delivery_id, () => riderAdvance(active.delivery_id, "reached_customer"), active.delivery_id + "reached_customer")}
                  disabled={busy === active.delivery_id + "reached_customer"}
                  className="rounded-full border border-stone-300 px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-ember-300"
                >
                  At the door
                </button>

                <span className="ml-auto flex items-center gap-2">
                  <input
                    value={otp[active.delivery_id] ?? ""}
                    onChange={(event) =>
                      setOtp((current) => ({ ...current, [active.delivery_id]: event.target.value }))
                    }
                    inputMode="numeric"
                    maxLength={4}
                    placeholder="Door code"
                    className="w-24 rounded-xl border border-stone-300 px-2 py-1.5 text-sm tracking-widest"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      run(
                        active.delivery_id,
                        () => riderComplete(active.delivery_id, otp[active.delivery_id] ?? ""),
                        active.delivery_id + "complete",
                      )
                    }
                    disabled={busy === active.delivery_id + "complete" || (otp[active.delivery_id] ?? "").length < 4}
                    className="rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
                  >
                    Complete
                  </button>
                </span>
              </div>
            </article>
          ))}
        </section>
      ) : null}

      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Offers</h2>
        {feed.offers.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-muted">
            {offline
              ? "Go online to start receiving delivery offers."
              : "No offers yet. They appear when a nearby restaurant accepts an order."}
          </div>
        ) : (
          feed.offers.map((offer) => (
            <article key={offer.delivery_id} className="rounded-2xl border border-ember-200 bg-ember-50/60 p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">{offer.restaurant_name}</p>
                  <p className="text-sm text-stone-600">{offer.drop_address}</p>
                  <p className="text-xs text-muted">
                    {offer.order_number} · {offer.item_count} items · {offer.distance_km} km
                  </p>
                </div>
                <div className="text-right text-sm">
                  <p className="font-semibold">Collect {money(offer.collect_paise)}</p>
                  <p className="text-xs text-muted">You earn {money(offer.rider_fee_paise)}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => run(offer.delivery_id, () => riderAccept(offer.delivery_id), offer.delivery_id + "accept")}
                disabled={busy === offer.delivery_id + "accept"}
                className="mt-3 rounded-full bg-ember-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-ember-700 disabled:opacity-60"
              >
                {busy === offer.delivery_id + "accept" ? "Claiming…" : "Accept delivery"}
              </button>
            </article>
          ))
        )}
      </section>
    </div>
  );
}

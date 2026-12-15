"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { clearSession, loadSession, queryForLocation, saveSession, type Session } from "@/lib/client";
import { money } from "@/lib/format";
import {
  type Cart,
  type SavedAddress,
  createAddress,
  fetchCart,
  listAddresses,
  placeOrder,
  requestOtp,
  verifyOtp,
} from "@/lib/shop";

const DEFAULT_POINT = { latitude: 18.5596, longitude: 73.7808 };

export default function CheckoutPage() {
  const router = useRouter();
  const [cart, setCart] = useState<Cart | null | undefined>(undefined);
  const [session, setSession] = useState<Session | null>(null);
  const [addresses, setAddresses] = useState<SavedAddress[]>([]);
  const [addressId, setAddressId] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setSession(loadSession());
    void fetchCart(queryForLocation()).then(setCart).catch(() => setCart(null));
  }, []);

  // Price the bill for the chosen address: the order is priced with the same coordinates.
  useEffect(() => {
    const chosen = addresses.find((address) => address.id === addressId);
    if (!chosen) return;
    void fetchCart(`?lat=${chosen.latitude}&lng=${chosen.longitude}`)
      .then(setCart)
      .catch(() => undefined);
  }, [addressId, addresses]);

  useEffect(() => {
    if (!session) return;
    void listAddresses()
      .then((rows) => {
        setAddresses(rows);
        if (rows[0]) setAddressId(rows[0].id);
      })
      .catch(() => undefined);
  }, [session]);

  async function submitOrder() {
    if (!addressId) {
      setError("Choose a delivery address");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const order = await placeOrder(addressId);
      router.push(`/orders/${order.id}`);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not place the order");
      setBusy(false);
    }
  }

  if (cart === undefined) {
    return <p className="py-16 text-center text-sm text-muted">Loading checkout…</p>;
  }
  if (cart === null) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200/80 bg-white p-10 text-center shadow-card">
        <h1 className="text-xl font-semibold">Nothing to check out</h1>
        <Link href="/" className="mt-4 inline-block text-sm font-medium text-ember-700 hover:underline">
          Back to restaurants
        </Link>
      </div>
    );
  }

  const { breakdown } = cart.quote;

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <div className="space-y-5">
        <h1 className="text-xl font-semibold tracking-tight">Checkout</h1>

        {session ? (
          <div className="flex items-center justify-between rounded-2xl border border-stone-200 bg-white px-4 py-3 text-sm">
            <span className="text-stone-600">
              Signed in as <strong className="text-ink">{session.phone}</strong>
            </span>
            <button
              type="button"
              onClick={() => {
                clearSession();
                setSession(null);
              }}
              className="text-xs font-medium text-stone-500 hover:text-red-600"
            >
              Sign out
            </button>
          </div>
        ) : (
          <LoginCard onDone={setSession} />
        )}

        {session ? (
          <AddressSection
            addresses={addresses}
            addressId={addressId}
            onSelect={setAddressId}
            onCreated={(address) => {
              setAddresses((current) => [...current, address]);
              setAddressId(address.id);
            }}
            onError={setError}
          />
        ) : null}

        {error ? (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
        ) : null}
      </div>

      <aside className="h-fit rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">
          {cart.restaurant_name}
        </h2>
        <ul className="mt-3 space-y-1 text-sm text-stone-700">
          {cart.items.map((line) => (
            <li key={line.line_id} className="flex justify-between gap-3">
              <span>
                {line.quantity} × {line.name}
              </span>
              <span>{money(line.line_total_paise)}</span>
            </li>
          ))}
        </ul>
        <div className="mt-3 flex items-center justify-between border-t border-stone-200 pt-3 text-base font-semibold">
          <span>To pay</span>
          <span>{money(breakdown.total_paise)}</span>
        </div>
        <p className="mt-1 text-xs text-muted">
          Includes {money(breakdown.tax_paise)} taxes and {money(breakdown.delivery_fee_paise)}{" "}
          delivery
        </p>

        <button
          type="button"
          onClick={submitOrder}
          disabled={!session || !addressId || busy || !breakdown.meets_minimum}
          className="mt-4 w-full rounded-full bg-ember-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-ember-700 disabled:bg-stone-300"
        >
          {busy ? "Placing…" : "Place order · cash on delivery"}
        </button>
        <p className="mt-2 text-center text-xs text-muted">
          Pay the rider when the food arrives.
        </p>
      </aside>
    </div>
  );
}

function LoginCard({ onDone }: { onDone: (session: Session) => void }) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState<string | null>(null);
  const [stage, setStage] = useState<"phone" | "code">("phone");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function sendCode() {
    setBusy(true);
    setError(null);
    try {
      const result = await requestOtp(phone);
      setDevCode(result.dev_code);
      setStage("code");
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "Could not send the code");
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    setBusy(true);
    setError(null);
    try {
      const session = await verifyOtp(phone, code);
      saveSession(session);
      onDone(session);
    } catch (failure) {
      setError((failure as { message?: string }).message ?? "That code did not work");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
      <h2 className="font-semibold">Sign in to place the order</h2>
      <p className="mt-1 text-sm text-muted">Browsing is open to everyone. Ordering needs a phone number.</p>

      {stage === "phone" ? (
        <div className="mt-4 flex flex-wrap gap-2">
          <input
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            inputMode="tel"
            placeholder="98765 43210"
            className="flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm outline-none focus:border-ember-500"
          />
          <button
            type="button"
            onClick={sendCode}
            disabled={phone.trim().length < 8 || busy}
            className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
          >
            {busy ? "Sending…" : "Send code"}
          </button>
        </div>
      ) : (
        <div className="mt-4 space-y-2">
          <p className="text-sm text-stone-600">Code sent to {phone}</p>
          <div className="flex flex-wrap gap-2">
            <input
              value={code}
              onChange={(event) => setCode(event.target.value)}
              inputMode="numeric"
              maxLength={6}
              placeholder="6-digit code"
              className="flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm tracking-widest outline-none focus:border-ember-500"
            />
            <button
              type="button"
              onClick={confirm}
              disabled={code.trim().length < 4 || busy}
              className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
            >
              {busy ? "Checking…" : "Sign in"}
            </button>
          </div>
          {devCode ? (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
              Development mode: no SMS is sent, the code is {devCode}.
            </p>
          ) : null}
          <button
            type="button"
            onClick={() => setStage("phone")}
            className="text-xs font-medium text-stone-500 hover:text-ember-700"
          >
            Use a different number
          </button>
        </div>
      )}

      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
    </section>
  );
}

function AddressSection({
  addresses,
  addressId,
  onSelect,
  onCreated,
  onError,
}: {
  addresses: SavedAddress[];
  addressId: string;
  onSelect: (id: string) => void;
  onCreated: (address: SavedAddress) => void;
  onError: (message: string) => void;
}) {
  const [form, setForm] = useState({ label: "Home", line1: "", city: "Pune", pincode: "" });
  const [open, setOpen] = useState(addresses.length === 0);
  const [busy, setBusy] = useState(false);
  const [coords, setCoords] = useState<{ latitude: number; longitude: number } | null>(null);
  const [locating, setLocating] = useState(false);

  function useMyLocation() {
    if (!navigator.geolocation) {
      onError("This browser cannot share a location");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCoords({ latitude: position.coords.latitude, longitude: position.coords.longitude });
        setLocating(false);
      },
      () => {
        setLocating(false);
        onError("Location permission denied, using the area centre instead");
      },
      { timeout: 8000 },
    );
  }

  async function save() {
    setBusy(true);
    try {
      const created = await createAddress({
        label: form.label,
        line1: form.line1,
        city: form.city,
        pincode: form.pincode,
        latitude: coords?.latitude ?? DEFAULT_POINT.latitude,
        longitude: coords?.longitude ?? DEFAULT_POINT.longitude,
      });
      onCreated(created);
      setOpen(false);
    } catch (failure) {
      onError((failure as { message?: string }).message ?? "Could not save the address");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-card">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Deliver to</h2>
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          className="text-xs font-medium text-ember-700 hover:underline"
        >
          {open ? "Cancel" : "New address"}
        </button>
      </div>

      {addresses.length > 0 ? (
        <ul className="mt-3 space-y-2">
          {addresses.map((address) => (
            <li key={address.id}>
              <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-stone-200 p-3 text-sm hover:border-ember-300">
                <input
                  type="radio"
                  name="address"
                  checked={addressId === address.id}
                  onChange={() => onSelect(address.id)}
                  className="mt-1 accent-[#ea580c]"
                />
                <span>
                  <span className="font-medium">{address.label}</span>
                  <span className="block text-stone-600">
                    {address.line1}, {address.city} {address.pincode}
                  </span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted">No saved address yet.</p>
      )}

      {open ? (
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <input
            value={form.line1}
            onChange={(event) => setForm({ ...form, line1: event.target.value })}
            placeholder="Flat, building, street"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm sm:col-span-2"
          />
          <input
            value={form.city}
            onChange={(event) => setForm({ ...form, city: event.target.value })}
            placeholder="City"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <input
            value={form.pincode}
            onChange={(event) => setForm({ ...form, pincode: event.target.value })}
            placeholder="Pincode"
            className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-stone-50 px-3 py-2 text-xs text-stone-600 sm:col-span-2">
            <span>
              Delivery pin:{" "}
              {coords
                ? `${coords.latitude.toFixed(4)}, ${coords.longitude.toFixed(4)}`
                : `area centre (${DEFAULT_POINT.latitude}, ${DEFAULT_POINT.longitude})`}
            </span>
            <button
              type="button"
              onClick={useMyLocation}
              disabled={locating}
              className="font-medium text-ember-700 hover:underline disabled:opacity-50"
            >
              {locating ? "Locating…" : "Use my current location"}
            </button>
          </div>
          <button
            type="button"
            onClick={save}
            disabled={busy || form.line1.trim().length < 3 || form.pincode.trim().length < 4}
            className="rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-white sm:col-span-2 disabled:bg-stone-300"
          >
            {busy ? "Saving…" : "Save address"}
          </button>
        </div>
      ) : null}
    </section>
  );
}

"use client";

import { useEffect, useState } from "react";

import { PhoneLogin } from "@/components/PhoneLogin";
import { MenuManager } from "@/components/partner/MenuManager";
import { OrdersBoard } from "@/components/partner/OrdersBoard";
import { ShopSettings } from "@/components/partner/ShopSettings";
import { loadSession, logout, type Session } from "@/lib/client";

type Tab = "orders" | "menu" | "shop";

const TABS: { id: Tab; label: string }[] = [
  { id: "orders", label: "Live orders" },
  { id: "menu", label: "Menu" },
  { id: "shop", label: "Shop settings" },
];

export default function PartnerPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState<Tab>("orders");

  useEffect(() => {
    setSession(loadSession());
    setReady(true);
  }, []);

  if (!ready) return null;

  if (!session) {
    return (
      <PhoneLogin
        title="Restaurant console"
        hint="Sign in with the partner account for your kitchen."
        onDone={setSession}
        demoAccounts={[{ label: "Partner · Konkani Spice", phone: "9000000002" }]}
      />
    );
  }

  if (session.roles && !session.roles.includes("partner")) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-card">
        <h1 className="font-semibold">This account is not a partner</h1>
        <p className="mt-2 text-sm text-muted">
          Signed in as {session.phone}. Use the restaurant&apos;s phone number, or apply for a
          partner account first.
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

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Restaurant console</h1>
          <p className="text-sm text-muted">Signed in as {session.phone}</p>
        </div>
        <button
          type="button"
          onClick={async () => {
            await logout();
            setSession(null);
          }}
          className="text-sm font-medium text-stone-500 hover:text-red-600"
        >
          Sign out
        </button>
      </div>

      <div className="flex gap-2 border-b border-stone-200 pb-2">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
              tab === item.id
                ? "bg-ink text-white"
                : "border border-stone-200 bg-white text-stone-600 hover:border-ember-300"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "orders" ? <OrdersBoard /> : null}
      {tab === "menu" ? <MenuManager /> : null}
      {tab === "shop" ? <ShopSettings /> : null}
    </div>
  );
}

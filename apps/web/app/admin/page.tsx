"use client";

import { useEffect, useState } from "react";

import { PhoneLogin } from "@/components/PhoneLogin";
import { RidersPanel } from "@/components/admin/RidersPanel";
import { VendorsPanel } from "@/components/admin/VendorsPanel";
import { ZonesPanel } from "@/components/admin/ZonesPanel";
import { loadSession, logout, type Session } from "@/lib/client";

type Tab = "vendors" | "zones" | "riders";

const TABS: { id: Tab; label: string }[] = [
  { id: "vendors", label: "Vendors" },
  { id: "zones", label: "Zones" },
  { id: "riders", label: "Riders" },
];

export default function AdminPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState<Tab>("vendors");

  useEffect(() => {
    setSession(loadSession());
    setReady(true);
  }, []);

  if (!ready) return null;

  if (!session) {
    return (
      <PhoneLogin
        title="Admin console"
        hint="Sign in with an admin phone number to approve vendors, manage zones and the rider roster."
        onDone={setSession}
        demoAccounts={[{ label: "Admin · Ops", phone: "9000000001" }]}
      />
    );
  }

  if (session.roles && !session.roles.includes("admin")) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-card">
        <h1 className="font-semibold">This account is not an admin</h1>
        <p className="mt-2 text-sm text-muted">
          Signed in as {session.phone}. Use the operator account, or an admin can promote this
          number in the database.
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
          <h1 className="text-xl font-semibold tracking-tight">Admin console</h1>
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

      {tab === "vendors" ? <VendorsPanel /> : null}
      {tab === "zones" ? <ZonesPanel /> : null}
      {tab === "riders" ? <RidersPanel /> : null}
    </div>
  );
}

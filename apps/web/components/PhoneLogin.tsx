"use client";

import { useState } from "react";

import { saveSession, type Session } from "@/lib/client";
import { requestOtp, verifyOtp } from "@/lib/shop";

/** Shared phone sign-in for the partner and rider consoles. */
export function PhoneLogin({
  title,
  hint,
  onDone,
}: {
  title: string;
  hint: string;
  onDone: (session: Session) => void;
}) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState<string | null>(null);
  const [stage, setStage] = useState<"phone" | "code">("phone");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function send() {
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
    <section className="mx-auto max-w-md rounded-3xl border border-stone-200/80 bg-white p-6 shadow-card">
      <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
      <p className="mt-1 text-sm text-muted">{hint}</p>

      {stage === "phone" ? (
        <div className="mt-4 flex gap-2">
          <input
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            inputMode="tel"
            placeholder="Phone number"
            className="flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm outline-none focus:border-ember-500"
          />
          <button
            type="button"
            onClick={send}
            disabled={busy || phone.trim().length < 8}
            className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
          >
            {busy ? "Sending…" : "Send code"}
          </button>
        </div>
      ) : (
        <div className="mt-4 space-y-2">
          <p className="text-sm text-stone-600">Code sent to {phone}</p>
          <div className="flex gap-2">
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
              disabled={busy || code.trim().length < 4}
              className="rounded-xl bg-ember-600 px-4 py-2 text-sm font-semibold text-white hover:bg-ember-700 disabled:bg-stone-300"
            >
              {busy ? "Checking…" : "Sign in"}
            </button>
          </div>
          {devCode ? (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
              Development mode: the code is {devCode}.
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

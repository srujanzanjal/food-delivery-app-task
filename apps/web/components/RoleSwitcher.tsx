"use client";

import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { loadSession, logout, saveSession, type Session } from "@/lib/client";
import { requestOtp, verifyOtp } from "@/lib/shop";

type Surface = { id: string; label: string; path: string; demoPhone: string };

// Demo phones from the seed script. Switching uses them directly in local mode;
// elsewhere the click just signs out and opens the surface's own login.
const SURFACES: Surface[] = [
  { id: "customer", label: "Customer", path: "/", demoPhone: "9876543210" },
  { id: "restaurant", label: "Restaurant", path: "/partner", demoPhone: "9000000002" },
  { id: "rider", label: "Rider", path: "/rider", demoPhone: "9000000030" },
  { id: "admin", label: "Admin", path: "/admin", demoPhone: "9000000001" },
];

function surfaceFor(pathname: string): string {
  if (pathname.startsWith("/partner")) return "restaurant";
  if (pathname.startsWith("/rider")) return "rider";
  if (pathname.startsWith("/admin")) return "admin";
  return "customer";
}

/** Visible role switcher and sign out, shown on every screen under the header. */
export function RoleSwitcher() {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    setSession(loadSession());
  }, [pathname]);

  useEffect(() => {
    const sync = () => setSession(loadSession());
    window.addEventListener("fd:session-changed", sync);
    return () => window.removeEventListener("fd:session-changed", sync);
  }, []);

  const active = surfaceFor(pathname);

  const switchTo = useCallback(
    async (surface: Surface) => {
      if (busy) return;
      setBusy(surface.id);
      try {
        // Already that role: just move to its surface.
        if (session && session.phone === `+91${surface.demoPhone}`) {
          router.push(surface.path);
          return;
        }
        if (session) await logout();

        const result = await requestOtp(surface.demoPhone);
        if (result.dev_code) {
          const next = await verifyOtp(surface.demoPhone, result.dev_code);
          saveSession(next);
          window.dispatchEvent(new Event("fd:session-changed"));
          setSession(next);
        }
        // Without the echo (production), the console shows its own login card.
        router.push(surface.path);
        router.refresh();
      } catch {
        router.push(surface.path);
      } finally {
        setBusy(null);
      }
    },
    [busy, router, session],
  );

  async function signOut() {
    setBusy("signout");
    await logout();
    setSession(null);
    router.push("/");
    router.refresh();
    setBusy(null);
  }

  return (
    <div className="border-b border-stone-200/70 bg-white/60">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-2 gap-y-1.5 px-4 py-2 text-xs">
        <span className="font-semibold uppercase tracking-wider text-stone-400">Role</span>
        <div className="flex flex-wrap gap-1.5">
          {SURFACES.map((surface) => (
            <button
              key={surface.id}
              type="button"
              onClick={() => void switchTo(surface)}
              disabled={busy !== null}
              aria-current={active === surface.id ? "page" : undefined}
              className={`chip transition ${
                active === surface.id ? "chip-active" : "hover:border-ember-300"
              } disabled:opacity-60`}
            >
              {busy === surface.id ? "Switching…" : surface.label}
            </button>
          ))}
        </div>

        <div className="ml-auto flex items-center gap-2">
          {session ? (
            <>
              <span className="hidden text-stone-500 sm:inline">Signed in as {session.phone}</span>
              <button
                type="button"
                onClick={() => void signOut()}
                disabled={busy !== null}
                className="rounded-full border border-stone-300 bg-white px-3 py-1 font-medium text-stone-700 transition hover:border-red-300 hover:text-red-700 disabled:opacity-60"
              >
                {busy === "signout" ? "Signing out…" : "Sign out"}
              </button>
            </>
          ) : (
            <span className="text-stone-400">Not signed in</span>
          )}
        </div>
      </div>
    </div>
  );
}

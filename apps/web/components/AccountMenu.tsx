"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { loadSession, logout, type Session } from "@/lib/client";

const SURFACES = [
  { href: "/", label: "Browse restaurants", role: null },
  { href: "/checkout", label: "Customer checkout", role: "customer" },
  { href: "/partner", label: "Restaurant console", role: "partner" },
  { href: "/rider", label: "Rider app", role: "rider" },
  { href: "/admin", label: "Admin console", role: "admin" },
];

/**
 * Header account menu: who is signed in, where they can go, and a real sign out.
 * One session spans all surfaces, so switching role means signing out and back in.
 */
export function AccountMenu() {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setSession(loadSession());
  }, [pathname]);

  useEffect(() => {
    const sync = () => setSession(loadSession());
    window.addEventListener("fd:session-changed", sync);
    return () => window.removeEventListener("fd:session-changed", sync);
  }, []);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (boxRef.current && !boxRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  async function signOut() {
    setOpen(false);
    await logout();
    setSession(null);
    router.push("/");
    router.refresh();
  }

  const roles = session?.roles ?? [];

  return (
    <div className="relative" ref={boxRef}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-label={session ? `Account menu, signed in as ${session.phone}` : "Account menu"}
        className="flex items-center gap-2 rounded-full border border-stone-200 bg-white px-3 py-2 text-sm font-medium text-stone-700 shadow-sm transition hover:border-ember-300 hover:text-ember-700"
      >
        <span aria-hidden className="grid h-5 w-5 place-items-center rounded-full bg-ink text-[10px] font-bold text-white">
          {session ? session.phone.slice(-2) : "?"}
        </span>
        <span className="hidden max-w-[9rem] truncate sm:inline">
          {session ? session.phone : "Sign in"}
        </span>
      </button>

      {open ? (
        <div className="absolute right-0 z-40 mt-2 w-72 rounded-2xl border border-stone-200 bg-white p-3 shadow-card">
          {session ? (
            <div className="border-b border-stone-100 pb-2">
              <p className="text-xs text-muted">Signed in as</p>
              <p className="text-sm font-semibold">{session.phone}</p>
              <div className="mt-1 flex flex-wrap gap-1">
                {roles.map((role) => (
                  <span
                    key={role}
                    className="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-stone-600"
                  >
                    {role}
                  </span>
                ))}
              </div>
            </div>
          ) : (
            <p className="border-b border-stone-100 pb-2 text-xs text-muted">
              Not signed in. Pick a surface; consoles sign you in on the way.
            </p>
          )}

          <ul className="mt-2 space-y-0.5">
            {SURFACES.map((surface) => {
              const allowed = surface.role === null || roles.includes(surface.role);
              return (
                <li key={surface.href}>
                  <Link
                    href={surface.href}
                    onClick={() => setOpen(false)}
                    className="flex items-center justify-between rounded-lg px-2 py-1.5 text-sm text-stone-700 hover:bg-stone-50"
                  >
                    <span>{surface.label}</span>
                    {session ? (
                      <span className={`text-xs ${allowed ? "text-leaf-600" : "text-stone-300"}`}>
                        {allowed ? "✓" : "—"}
                      </span>
                    ) : null}
                  </Link>
                </li>
              );
            })}
          </ul>

          {session ? (
            <>
              <button
                type="button"
                onClick={() => void signOut()}
                className="mt-2 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm font-semibold text-stone-700 hover:border-red-300 hover:text-red-700"
              >
                Sign out
              </button>
              <p className="mt-2 text-[11px] leading-snug text-muted">
                To switch roles, sign out and open the other console; demo accounts sign in with
                one click.
              </p>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

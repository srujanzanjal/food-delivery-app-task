import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-lg rounded-3xl border border-stone-200/80 bg-white p-10 text-center shadow-card">
      <p className="text-5xl" aria-hidden>
        🍽️
      </p>
      <h1 className="mt-4 text-2xl font-semibold tracking-tight">This kitchen is not on the map</h1>
      <p className="mt-2 text-sm text-muted">
        The restaurant may have closed, or the address is wrong. The feed still has plenty of
        options.
      </p>
      <Link
        href="/"
        className="mt-6 inline-flex rounded-full bg-ember-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-ember-700"
      >
        Back to restaurants
      </Link>
    </div>
  );
}

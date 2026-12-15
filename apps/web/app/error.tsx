"use client";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto max-w-lg rounded-3xl border border-stone-200/80 bg-white p-10 text-center shadow-card">
      <h1 className="text-2xl font-semibold tracking-tight">We could not reach the kitchen</h1>
      <p className="mt-2 text-sm text-muted">
        The API did not answer. Check that the backend is running, then try again.
      </p>
      <button
        type="button"
        onClick={reset}
        className="mt-6 inline-flex rounded-full bg-ember-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-ember-700"
      >
        Try again
      </button>
    </div>
  );
}

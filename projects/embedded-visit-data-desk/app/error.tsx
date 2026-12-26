"use client";

export default function Broken({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="broken">
      <h1>The desk is not ready</h1>
      <p>Its database did not answer. This can happen in the first seconds after a start.</p>
      <button className="primary" onClick={() => (reset(), location.reload())}>Try again</button>
    </main>
  );
}

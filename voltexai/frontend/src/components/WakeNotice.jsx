// src/components/WakeNotice.jsx — tells the user the API is starting up, instead
// of leaving a form spinning (the API sleeps when idle on free hosting).
import { useEffect, useState } from "react";

export function WakeNotice() {
  const [waking, setWaking] = useState(false);
  useEffect(() => {
    const on = (e) => setWaking(Boolean(e.detail?.waking));
    window.addEventListener("vx:api-waking", on);
    return () => window.removeEventListener("vx:api-waking", on);
  }, []);
  if (!waking) return null;
  return (
    <div className="vx-wake" role="status" aria-live="polite">
      <span className="vx-live-dot-sm" aria-hidden="true" /> Starting the VoltexAI server… this can take
      up to a minute after it has been idle. Your request will go through automatically.
    </div>
  );
}

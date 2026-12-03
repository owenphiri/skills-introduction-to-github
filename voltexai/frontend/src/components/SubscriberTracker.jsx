// src/components/SubscriberTracker.jsx — live trader counter.
// Polls /api/live/subscribers: the real number of accounts, grouped by region.
// It only moves when someone actually signs up.
import { useEffect, useRef, useState } from "react";
import { subscribersService } from "../services/hub";

function useCountUp(target) {
  const [val, setVal] = useState(target);
  const ref = useRef(target);
  useEffect(() => {
    const from = ref.current;
    if (from === target) return;
    const start = performance.now();
    const dur = 900;
    let raf;
    const step = (t) => {
      const p = Math.min(1, (t - start) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      setVal(Math.round(from + (target - from) * eased));
      if (p < 1) raf = requestAnimationFrame(step);
      else ref.current = target;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return val;
}

function agoLabel(s) {
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

export function SubscriberTracker({ compact = false }) {
  const [d, setD] = useState(null);
  const [target, setTarget] = useState(0);

  useEffect(() => {
    let alive = true;
    const load = () => subscribersService.live().then((r) => {
      if (!alive) return;
      setD(r); setTarget(r.total);
    }).catch(() => {});
    load();
    const poll = setInterval(load, 60000);
    return () => { alive = false; clearInterval(poll); };
  }, []);

  const shown = useCountUp(target);
  if (!d) return null;

  return (
    <section className={`vx-subtrack ${compact ? "compact" : ""}`}>
      <div className="vx-subtrack-main">
        <span className="vx-live-badge">● REAL-TIME</span>
        <div>
          <div className="vx-subtrack-count">{shown.toLocaleString()}</div>
          <div className="vx-subtrack-label">
            registered traders{d.countries ? ` across ${d.countries} ${d.countries === 1 ? "country" : "countries"}` : ""}
            {d.week > 0 && <> · {d.week.toLocaleString()} joined this week</>}
          </div>
        </div>
      </div>
      {!compact && (
        <>
          {d.regions.length > 0 && <div className="vx-subtrack-regions">
            {d.regions.map((r) => (
              <div key={r.name} className="vx-subtrack-region">
                <span>{r.flag} {r.name}</span>
                <b>{r.count.toLocaleString()}</b>
              </div>
            ))}
          </div>}
          {d.recent.length > 0 && <div className="vx-subtrack-recent">
            {d.recent.slice(0, 4).map((j, i) => (
              <div key={i} className="vx-subtrack-join">
                New trader{j.country ? <> from <b>{j.country}</b></> : " joined"}
                <small>{agoLabel(j.ago_s)}</small>
              </div>
            ))}
          </div>}
        </>
      )}
    </section>
  );
}

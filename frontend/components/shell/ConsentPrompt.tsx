"use client";

import { useEffect, useState } from "react";
import { chooseAnalytics, needsConsent } from "@/lib/analytics";

/**
 * Asks once whether the visitor allows usage analytics (Antti 24.12, item 89). Shown only on a production host before a choice is made
 * (lib/analytics-gate.ts:showConsentPrompt), so never on a laptop or in a rehearsal. Nothing is loaded or sent before a yes. The two answers
 * look the same so neither is pushed.
 */
export default function ConsentPrompt() {
  const [open, setOpen] = useState(false);
  useEffect(() => { setOpen(needsConsent()); }, []);
  if (!open) return null;
  const answer = (choice: "granted" | "denied") => { chooseAnalytics(choice); setOpen(false); };
  return (
    <div role="region" aria-label="Usage analytics" data-consent-prompt
         style={{ position: "fixed", left: 16, right: 16, bottom: 16, zIndex: 50, maxWidth: 560, margin: "0 auto", padding: "12px 16px",
                  background: "var(--white)", color: "var(--text)", border: "1px solid var(--border)", borderRadius: 10,
                  boxShadow: "0 4px 16px rgba(0,0,0,.12)", display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", fontSize: 14 }}>
      <span style={{ flex: "1 1 260px" }}>
        May we count anonymous page views (Google Analytics and Amplitude) to see which parts of this demo are used? Nothing is sent unless you allow it.
      </span>
      <span style={{ display: "flex", gap: 8 }}>
        <button type="button" className="btn btn-ghost" data-consent="denied" onClick={() => answer("denied")}>No thanks</button>
        <button type="button" className="btn btn-ghost" data-consent="granted" onClick={() => answer("granted")}>Allow</button>
      </span>
    </div>
  );
}

"use client";

import type { SnapshotNotice as Notice } from "@/lib/types";

/**
 * Shown when a view's numbers come from the saved snapshot because live Aito is unavailable (td-20261222142227862764). The server writes the
 * words (src/precompute_store.py `snapshot_notice`), with the snapshot's date when it was recorded, so the page never claims to be live when it is not.
 */
export default function SnapshotNotice({ notice }: { notice?: Notice | null }) {
  if (!notice) return null;
  return (
    <div className="card" role="status" style={{ marginBottom: 12, borderColor: "var(--amber, #b7791f)", fontSize: 13, color: "var(--text-2)" }}>
      {notice.text}
    </div>
  );
}

import type { Kind } from "@/lib/kpi";

/** What kind of answer a block is (ADR 0065): a sum over the shop's rows, a formula over its own history, or Aito's prediction. Words,
 *  not colour alone. */
const KIND: Record<Kind, { label: string; title: string; color: string; bg: string; border: string }> = {
  counted: { label: "Counted", title: "A sum over the shop's own rows", color: "var(--text)", bg: "var(--bg)", border: "var(--border)" },
  arithmetic: { label: "Arithmetic", title: "A formula over the shop's own history, not an Aito prediction", color: "var(--blue)", bg: "var(--blue-bg)", border: "var(--blue-border)" },
  aito: { label: "Aito", title: "Aito's prediction or estimate, with its evidence", color: "var(--purple)", bg: "var(--purple-bg)", border: "var(--purple)" },
};

export default function KindBadge({ kind }: { kind: Kind }) {
  const k = KIND[kind];
  return (
    <span title={k.title} data-kind={kind} style={{
      fontSize: 11, fontWeight: 700, padding: "2px 8px", borderRadius: 10, whiteSpace: "nowrap",
      color: k.color, background: k.bg, border: `1px solid ${k.border}`,
    }}>
      {k.label}
    </span>
  );
}

"""The generator's report: what the world contains and whether its planted patterns can be recovered by plain counting.

Run: `uv run python -m booking_demo.report [seed]`. It also writes the tables to booking_demo/data/ (gitignored).
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from booking_demo.generator import World, generate

DATA_DIR = Path(__file__).resolve().parent / "data"


def write_tables(world: World, directory: Path = DATA_DIR) -> None:
    directory.mkdir(exist_ok=True)
    for name in ("venues", "extras", "proposals", "proposal_extras", "heldout_proposals", "answer_key"):
        (directory / f"{name}.json").write_text(json.dumps(getattr(world, name), separators=(",", ":")))


def rate(rows: list[dict], key, flag: str) -> dict:
    seen = defaultdict(lambda: [0, 0])
    for row in rows:
        k = key(row)
        seen[k][0] += bool(row[flag])
        seen[k][1] += 1
    return {k: (round(a / n, 3), n) for k, (a, n) in sorted(seen.items())}


def report(world: World) -> str:
    venues = {v["venue_id"]: v for v in world.venues}
    p = world.proposals
    lines = [f"# Booking world report", "",
             f"- venues {len(world.venues)} (new: {sum(v['is_new'] for v in world.venues)}), proposals {len(p)} training and {len(world.heldout_proposals)} held out, "
             f"extras rows {len(world.proposal_extras)}, answer-key requests {len(world.answer_key)}",
             f"- acceptance rate {sum(x['accepted'] for x in p) / len(p):.3f}", ""]
    counts = Counter(x["venue"] for x in p)
    per = sorted(counts[v] for v in venues)
    lines.append(f"- proposals per venue: min {per[0]}, quartile {per[len(per) // 4]}, median {per[len(per) // 2]}, max {per[-1]}; "
                 f"new venues: {sorted(counts[v] for v in venues if venues[v]['is_new'])}")
    lines += ["", "## Planted patterns, recovered by counting the training proposals", ""]
    lines.append(f"- event kind x venue type, accepted share: {rate(p, lambda x: (x['event_kind'], venues[x['venue']]['type']), 'accepted')}")
    out = [x for x in p if venues[x["venue"]]["outdoor"]]
    lines.append(f"- outdoor venues, rainy vs dry season: {rate(out, lambda x: x['weather'], 'accepted')}; indoor: "
                 f"{rate([x for x in p if not venues[x['venue']]['outdoor']], lambda x: x['weather'], 'accepted')}")
    lines.append(f"- price vs budget: {rate(p, lambda x: x['price_vs_budget'], 'accepted')}")
    lines.append(f"- fill: {rate(p, lambda x: x['fill_band'], 'accepted')}")
    lines.append(f"- NULL, venue rating (terciles): {rate(p, lambda x: min(2, int((venues[x['venue']]['rating'] - 3.4) / 0.5)), 'accepted')}")
    held = world.heldout_proposals
    residual = defaultdict(list)
    for x in held:
        residual[min(2, int((venues[x["venue"]]["rating"] - 3.4) / 0.5))].append(x["accepted"] - x["p_true"])
    lines.append(f"- NULL, venue rating, held-out outcome minus the truth's probability (0 means rating adds nothing): "
                 f"{ {k: round(sum(v) / len(v), 3) for k, v in sorted(residual.items())} }; "
                 f"all {sum(sum(v) for v in residual.values()) / len(held):+.3f} over {len(held)} proposals")
    lines += ["", "## Extras (share added among accepted proposals)", ""]
    lines.append(f"- by extra: {rate(world.proposal_extras, lambda x: x['extra'], 'added')}")
    lines.append(f"- av_equipment by event kind and size: "
                 f"{rate([e for e in world.proposal_extras if e['extra'] == 'av_equipment'], lambda x: (x['event_kind'], x['size_band']), 'added')}")
    lines.append(f"- NULL, decoy welcome_flowers by event kind: "
                 f"{rate([e for e in world.proposal_extras if e['extra'] == 'welcome_flowers'], lambda x: x['event_kind'], 'added')}")
    return "\n".join(lines)


if __name__ == "__main__":
    world = generate(seed=int(sys.argv[1]) if len(sys.argv) > 1 else 42)
    write_tables(world)
    print(report(world))

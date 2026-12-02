"""Rewrite a stored release through the release-6 brand mapping (data/rebrand.py), in place, with no engine and no model.

The generator applies the mapping when it writes its tables (data/generate_fixtures.py). The other files under data/ are
DERIVED from those tables by scripts that read Aito or a language model (precomputed views, evidence, agent runs, ask
conversations, search evaluation, customer profiles, the trial release). Only strings change between release 5 and 6,
and those files hold release-5 strings, so they are rewritten here instead of re-derived: no engine call, no spend,
every number kept. Each file is written back in the exact format it was read in, or the script stops.

    python -m scripts.rebrand_release            # rewrite every JSON file under data/
    python -m scripts.rebrand_release --check    # write nothing; exit 1 if a file would change or a real brand survives
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from data.rebrand import Rebrander, check_mapping, product_name_map, scan_for_real_brands

DATA = Path(__file__).resolve().parents[1] / "data"

# The ways the repository's writers lay out JSON: json.dumps with an indent of 1, 2 or 4 or compact separators, escaped or
# not, with or without a final newline, and one row per line. A file must come back byte for byte in one of them, or it
# is not touched.
def _formats() -> dict:
    out = {}
    for ascii_ in (False, True):
        for nl in ("\n", ""):
            for indent in (1, 2, 4):
                out[f"indent{indent}{'-ascii' if ascii_ else ''}{'-nl' if nl else ''}"] = (lambda i, a, e: lambda obj: json.dumps(obj, ensure_ascii=a, indent=i) + e)(indent, ascii_, nl)
            out[f"compact{'-ascii' if ascii_ else ''}{'-nl' if nl else ''}"] = (lambda a, e: lambda obj: json.dumps(obj, ensure_ascii=a, separators=(",", ":")) + e)(ascii_, nl)
    out["row-per-line"] = lambda obj: "[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in obj) + "\n]\n"
    return out


FORMATS = _formats()


# Hand-written judged sets: their brand queries ("royal canin", the misspelling "royal canine") need new hand-made
# queries for the new names, and the evaluation re-run. Not rewritten here; the scan still reports them, so the release
# fails B1 until they are done by hand.
HAND_WRITTEN = frozenset({"search_eval/queries.json", "search_eval/queries_heldout.json"})
# Recorded model answers: never rewritten here, because a model's answer is not shown in words it did not write. Whether
# they are re-recorded on release 6 or edited with a note is the owner's decision (docs/notes, release 6).
RECORDED = "ask_conversations/"


def layout_of(path: Path, text: str, obj) -> str:
    for name, dump in FORMATS.items():
        try:
            if dump(obj) == text:
                return name
        except TypeError:  # row-per-line on a non-list
            continue
    raise ValueError(f"{path}: none of the known layouts reproduces this file byte for byte; not rewriting it")


# release 5 as committed on main (its data/ is identical at 169dde1); not HEAD, which holds release 6 once it is committed
RELEASE_5 = "9405b60"


def rebrander_for_release() -> Rebrander:
    """Built from the release-5 product names as COMMITTED (RELEASE_5), never from the working tree: once products.json
    is rewritten, its names no longer start with a release-5 brand, and a map built from it would miss every name."""
    def committed(rel: str) -> list[dict]:
        return json.loads(subprocess.run(["git", "show", f"{RELEASE_5}:data/{rel}"], cwd=DATA.parent, check=True, capture_output=True, text=True).stdout)
    check_mapping()
    # the trial release names its products its own way: both catalogues' names are mapped
    names = product_name_map(committed("products.json")) | product_name_map(committed("trial/products.json"))
    return Rebrander(names)


def committed_text(path: Path) -> str | None:
    """The file as committed in RELEASE_5, or None for a file git does not track (a generated, ignored one)."""
    rel = path.relative_to(DATA.parent).as_posix()
    r = subprocess.run(["git", "show", f"{RELEASE_5}:{rel}"], cwd=DATA.parent, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def main(argv: list[str]) -> int:
    check_only = "--check" in argv
    files = sorted(p for p in DATA.rglob("*.json") if p.is_file())
    rebrander = None if check_only else rebrander_for_release()
    # two phases: every file's layout and new text first, and only then any write, so a file that cannot be laid out
    # back stops the run before anything changed
    writes, survivors = [], {}
    for path in files:
        # rewrite FROM the committed release, not the working tree: a run is then the same function of release 5 whatever
        # an earlier, interrupted or different run left in the file
        rel = path.relative_to(DATA).as_posix()
        rewritten_here = not check_only and rel not in HAND_WRITTEN and not rel.startswith(RECORDED)
        # a file edited by hand (or left as recorded) is scanned as it stands in the working tree
        text = (committed_text(path) if rewritten_here else None) or path.read_text(encoding="utf-8")
        obj = json.loads(text)
        if rewritten_here:
            new_obj = rebrander.value(obj)
            new_text = FORMATS[layout_of(path, text, obj)](new_obj) if new_obj != obj else text
            if new_text != path.read_text(encoding="utf-8"):
                writes.append((path, new_text))
            obj = new_obj
        hits = list(scan_for_real_brands(obj, str(path.relative_to(DATA))))
        if hits:
            survivors[str(path.relative_to(DATA))] = hits[:3]
    for path, new_text in writes:
        path.write_text(new_text, encoding="utf-8")
    changed = [path.relative_to(DATA) for path, _ in writes]
    print(f"{len(files)} files scanned, {len(changed)} rewritten")
    for p in changed:
        print(f"  rewritten {p}")
    if survivors:
        print("REAL BRANDS SURVIVE (check B1):")
        for f, hits in survivors.items():
            print(f"  {f}: {hits}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

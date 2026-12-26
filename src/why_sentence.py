"""One condition of Aito's `$why`, said as a sentence.

Most conditions are a field and a value, and the popover prints them as chips. Some are not:
`{"$on": [A, B]}` is "A, given B", as in the query language, and `$or` and `$not` can hold several
conditions. Those are said in words:

    {"$on": [{"$and": [{"$not": {"text": {"$match": "reset"}}},
                       {"$not": {"text": {"$match": "link"}}}]},
             {"text": {"$match": "password"}}]}

    text contains neither reset nor link, although it contains password

An operator this module does not know is shown as Aito sent it, as JSON text: the reader sees that
something is there, and no page fails on it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any

PREDICATES = {"$match": "contains", "$has": "has", "$is": "is", "$numeric": "is", "$startsWith": "starts with"}
COMPARISONS = {"$gt": ">", "$gte": ">=", "$lt": "<", "$lte": "<="}
NEGATIVE = {"contains": "does not contain", "has": "does not have", "is": "is not", "starts with": "does not start with"}


@dataclass(frozen=True)
class _Condition:
    field: str
    verb: str       # one of PREDICATES or COMPARISONS
    value: str
    negated: bool = False


@dataclass(frozen=True)
class _Clause:
    subject: str | None   # the field, or None for a clause that is already whole
    said: str
    negated: bool = False

    def __str__(self) -> str:
        return self.said if self.subject is None else f"{self.subject} {self.said}"


def describe(proposition: Any) -> str:
    """The proposition as a sentence without a full stop."""
    condition = _condition_of(proposition)
    if condition is not None:
        return str(_clause([condition], "and"))
    members = _members_of(proposition)
    if members is not None:
        return " and ".join(map(str, _clauses(members, "and")))
    operator, operand = _only_item(proposition)
    if operator == "$or" and _is_filled_list(operand):
        return " or ".join(map(str, _clauses(operand, "or")))
    if operator == "$not" and isinstance(operand, dict) and operand:
        return f"not ({describe(operand)})"
    if operator == "$on" and isinstance(operand, list) and len(operand) == 2:
        return _given(*operand)
    return json.dumps(proposition, ensure_ascii=False, default=str)


def _given(claim: Any, given: Any) -> str:
    """"A, given B". An absence despite what is there reads "although"; the field is not said twice."""
    first, second = _top_clauses(claim), _top_clauses(given)
    link = "although" if all(clause.negated for clause in first) else "given that"
    same_field = len(first) == len(second) == 1 and first[0].subject is not None and first[0].subject == second[0].subject
    return f"{describe(claim)}, {link} {f'it {second[0].said}' if same_field else describe(given)}"


def _top_clauses(proposition: Any) -> list[_Clause]:
    operator, operand = _only_item(proposition)
    if operator == "$or" and _is_filled_list(operand):
        return _clauses(operand, "or")
    return _clauses(_opened(proposition), "and")


def _condition_of(proposition: Any) -> _Condition | None:
    """A single condition on one field, or None."""
    field, predicate = _only_item(proposition)
    if field is None:
        return None
    if field == "$not":
        inner = _condition_of(predicate)
        return None if inner is None else replace(inner, negated=not inner.negated)
    if field.startswith("$"):
        return None
    if not isinstance(predicate, (dict, list)):
        return _Condition(field, "is", _value_text(predicate))
    operator, value = _only_item(predicate)
    if operator == "$not":
        return _condition_of({"$not": {field: value}})
    verb = PREDICATES.get(operator) or COMPARISONS.get(operator)
    if verb is not None and not isinstance(value, (dict, list)):
        return _Condition(field, verb, _value_text(value))
    return None


def _members_of(proposition: Any) -> list | None:
    """The members of a conjunction, nested ones opened, or None when it is not one.

    "None of these" (`$not` over `$or`) is one too: not (a or b) is not a and not b.
    """
    if isinstance(proposition, dict) and len(proposition) > 1:
        return [m for field, predicate in proposition.items() for m in _opened({field: predicate})]
    key, operand = _only_item(proposition)
    if key in ("$and", "$group") and _is_filled_list(operand):
        return [m for part in operand for m in _opened(part)]
    inner, parts = _only_item(operand)
    if key == "$not" and inner == "$or" and _is_filled_list(parts):
        return [m for part in parts for m in _opened({"$not": part})]
    if key is not None and not key.startswith("$") and inner == "$and" and _is_filled_list(parts):
        return [m for part in parts for m in _opened({key: part})]
    if key is not None and not key.startswith("$") and isinstance(operand, dict) and len(operand) > 1:   # {"$gte": 10, "$lt": 50}
        return [m for operator, value in operand.items() for m in _opened({key: {operator: value}})]
    return None


def _opened(proposition: Any) -> list:
    members = _members_of(proposition)
    return [proposition] if members is None else members


def _clauses(members: list, joiner: str) -> list[_Clause]:
    """Conditions on the same field are said together; a member that holds several keeps brackets."""
    groups: dict[Any, list[_Condition] | _Clause] = {}
    for position, member in enumerate(members):
        condition = _condition_of(member)
        if condition is None:
            several = len(members) > 1 and _only_item(member)[0] in ("$on", "$or", "$and", "$group")
            groups[position] = _Clause(None, f"({describe(member)})" if several else describe(member))
        elif condition.verb not in NEGATIVE or (condition.negated and joiner == "or"):
            # Comparisons are said one by one, and "not a or not b" is not "neither a nor b".
            groups[position] = [condition]
        else:
            groups.setdefault((condition.field, condition.verb, condition.negated), []).append(condition)
    return [group if isinstance(group, _Clause) else _clause(group, joiner) for group in groups.values()]


def _clause(conditions: list[_Condition], joiner: str) -> _Clause:
    """"text contains a and b", "text contains neither a nor b"."""
    first, values = conditions[0], [c.value for c in conditions]
    if first.verb not in NEGATIVE:
        comparison = f"{first.field} {first.verb} {first.value}"
        return _Clause(None, f"not ({comparison})" if first.negated else comparison, first.negated)
    if not first.negated:
        said = f"{first.verb} {_listed(values, joiner)}"
    elif len(values) == 1:
        said = f"{NEGATIVE[first.verb]} {values[0]}"
    elif len(values) == 2:
        said = f"{first.verb} neither {values[0]} nor {values[1]}"
    else:
        said = f"{first.verb} none of {_listed(values, 'or')}"
    return _Clause(first.field, said, first.negated)


def _listed(values: list[str], last: str) -> str:
    return values[0] if len(values) == 1 else f"{', '.join(values[:-1])} {last} {values[-1]}"


def _only_item(proposition: Any) -> tuple[str | None, Any]:
    """The key and value of a dict with one key, else (None, None)."""
    if isinstance(proposition, dict) and len(proposition) == 1:
        return next(iter(proposition.items()))
    return None, None


def _is_filled_list(value: Any) -> bool:
    return isinstance(value, list) and len(value) > 0


def _value_text(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return json.dumps(value)
    return f"{value:g}" if isinstance(value, float) else str(value)

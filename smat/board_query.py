"""Compile SMAT search filters for MySQL's current-note projection only."""

from collections.abc import Sequence

from third_party.agensh import gquery

NOTE_TYPES = frozenset(
    {"CLAIM", "FACT", "FAIL", "OBSERVED", "PATCH_SUMMARY", "SUGGESTION"}
)


def _substring(term: str) -> str:
    literal = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{literal}%"


def compile_filter(
    run_id: str,
    *,
    query: str = "",
    types: Sequence[str] = (),
    note_id: str | None = None,
) -> tuple[str, tuple[str, ...]]:
    """Build a predicate and bound values; run_id comes from the authenticated lease.

    The caller must select from current notes, not a revision log. Pagination
    and limit apply after this predicate. The optional filters intersect.
    """
    if not run_id or not (query.strip() or types or note_id):
        raise ValueError("Require a run and a search filter")
    clauses = ["run_id = %s", "state = 'visible'"]
    params = [run_id]
    if note_id is not None:
        if not note_id:
            raise ValueError("Empty note ID")
        clauses.append("note_id = %s")
        params.append(note_id)
    if query.strip():
        if len(query) > 2048:
            raise ValueError("Query exceeds 2048 characters")
        node = gquery.parse(query)
        if gquery.count_terms(node) > 32:
            raise ValueError("Query exceeds 32 terms")
        predicate, terms = gquery.compile_sql(node, _substring)
        clauses.append(predicate)
        params.extend(terms)
    if types:
        if len(types) > len(NOTE_TYPES) or not set(types).issubset(NOTE_TYPES):
            raise ValueError("Invalid note types")
        clauses.append("type IN (" + ", ".join("%s" for _ in types) + ")")
        params.extend(types)
    return " AND ".join(clauses), tuple(params)

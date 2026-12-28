"""The validated tool contracts also supply Copilot's MCP input schemas."""

from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .board_query import NOTE_TYPES, compile_filter

NoteType = Literal[*sorted(NOTE_TYPES)]
Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class NoteBody(Arguments):
    text: str = Field(min_length=1, max_length=2048)
    detail: str | None = Field(None, max_length=8192)

    @field_validator("text")
    @classmethod
    def nonempty(cls, text):
        if not text.strip():
            raise ValueError("Blank note")
        return text


class Post(NoteBody):
    """Post a note to the shared board. A CLAIM signals your intent, not a lock."""

    type: NoteType


class Delete(Arguments):
    """Remove any visible note at its current version. Search again on conflict."""

    note_id: Identifier
    expected_version: int = Field(ge=1, le=2147483647)


class Edit(NoteBody, Delete):
    """Revise any visible note at its current version. Omit detail to keep it; null clears it. Search again on conflict."""


class Search(Arguments):
    """Filter current notes by query (&, |, parentheses), types or note_id. ID lookup includes detail."""

    query: str = Field("", max_length=2048)
    types: list[NoteType] = Field(default_factory=list, max_length=len(NOTE_TYPES))
    note_id: Identifier | None = None
    cursor: Identifier | None = None
    limit: int = Field(10, ge=1, le=20)


def error(code, message):
    return {"error": {"code": code, "message": message, "retryable": False}}


def post(cur, run, member, args, now):
    try:
        note = Post.model_validate(args)
    except ValidationError:
        return error("INVALID_NOTE", "Invalid note type, text or detail")
    nid = uuid4().hex
    owner = member if note.type == "CLAIM" else None
    cur.execute(
        """INSERT INTO notes(run_id,note_id,author,owner,type,content,detail,version,state)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,1,'visible')""",
        (run, nid, member, owner, note.type, note.text, note.detail),
    )
    cur.execute(
        """INSERT INTO revisions(run_id,note_id,version,editor,cause,at_ms,content,detail)
                   VALUES (%s,%s,1,%s,'post',%s,%s,%s)""",
        (run, nid, member, now, note.text, note.detail),
    )
    return {"result": {"note_id": nid, "version": 1}}


def revise(cur, run, member, name, args, now):
    try:
        change = (Edit if name == "edit" else Delete).model_validate(args)
    except ValidationError:
        return error("INVALID_NOTE", "Invalid note, version or replacement content")
    key = (run, change.note_id)
    cur.execute(
        """SELECT version,content,detail FROM notes
           WHERE run_id=%s AND note_id=%s AND state='visible' FOR UPDATE""",
        key,
    )
    note = cur.fetchone()
    if not note:
        return error("NOT_FOUND", "No such note")
    if note["version"] != change.expected_version:
        return error("VERSION_CONFLICT", "Search again before revising this note")
    state = "deleted"
    if isinstance(change, Edit):
        state = "visible"
        note["content"] = change.text
        if "detail" in change.model_fields_set:
            note["detail"] = change.detail
    version = note["version"] + 1
    cur.execute(
        """UPDATE notes SET state=%s,content=%s,detail=%s,version=%s
           WHERE run_id=%s AND note_id=%s""",
        (state, note["content"], note["detail"], version, *key),
    )
    cur.execute(
        """INSERT INTO revisions(run_id,note_id,version,editor,cause,at_ms,content,detail)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (*key, version, member, name, now, note["content"], note["detail"]),
    )
    return {"result": {"note_id": change.note_id, "version": version}}


def search(cur, run, args, *, references=None):
    try:
        filters = Search.model_validate(args)
        where, params = compile_filter(
            run, query=filters.query, types=filters.types, note_id=filters.note_id
        )
    except ValueError:
        return error("INVALID_QUERY", "Supply valid filters and pagination")
    if references is not None:
        # A copy can refresh original hits, never introduce unrelated new hits.
        if not references:
            return {"result": {"notes": [], "next_cursor": None}}
        where += " AND note_id IN %s"
        params += (tuple(references),)
    if filters.cursor:
        cur.execute(
            "SELECT seq FROM notes WHERE run_id=%s AND note_id=%s",
            (run, filters.cursor),
        )
        row = cur.fetchone()
        if not row:
            return error("INVALID_QUERY", "Invalid cursor")
        where += " AND seq > %s"
        params += (row["seq"],)
    detail = ", detail" if filters.note_id else ""
    cur.execute(
        f"""SELECT note_id,type,author,owner,content AS text,version{detail}
                    FROM notes WHERE {where} ORDER BY seq LIMIT %s""",
        params + (filters.limit + 1,),
    )
    rows = cur.fetchall()
    page = list(rows[: filters.limit])
    cursor = page[-1]["note_id"] if len(rows) > filters.limit else None
    return {"result": {"notes": page, "next_cursor": cursor}}


def close_claims(cur, run, now, owner=None, *, cause=None):
    # The run lock protects both statements. Snapshot only the claims being
    # closed now, not earlier retirements or explicit deletions.
    where = "run_id=%s AND type='CLAIM' AND state='visible'"
    params = (run,)
    if owner is not None:
        where += " AND owner=%s"
        params += (owner,)
    cur.execute(
        f"""INSERT INTO revisions(run_id,note_id,version,editor,cause,at_ms,content,detail)
            SELECT run_id,note_id,version+1,%s,%s,%s,content,detail FROM notes
            WHERE {where}""",
        (owner, cause or ("retire" if owner else "stop"), now, *params),
    )
    cur.execute(
        f"UPDATE notes SET state='closed',version=version+1 WHERE {where}", params
    )

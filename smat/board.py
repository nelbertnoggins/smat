"""The validated tool contracts also supply Copilot's MCP input schemas."""

from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .board_query import NOTE_TYPES, compile_filter

NoteType = Literal[*sorted(NOTE_TYPES)]
Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Post(Arguments):
    """Post a note to the shared board. A CLAIM signals your intent, not a lock."""

    type: NoteType
    text: str = Field(min_length=1, max_length=2048)
    detail: str | None = Field(None, max_length=8192)

    @field_validator("text")
    @classmethod
    def nonempty(cls, text):
        if not text.strip():
            raise ValueError("Blank note")
        return text


class Search(Arguments):
    """Filter current notes by query (&, |, parentheses), types or note_id. ID lookup includes detail."""

    query: str = Field("", max_length=2048)
    types: list[NoteType] = Field(default_factory=list, max_length=len(NOTE_TYPES))
    note_id: Identifier | None = None
    cursor: Identifier | None = None
    limit: int = Field(10, ge=1, le=20)


TOOLS = [
    {
        "name": name,
        "description": schema.__doc__,
        "inputSchema": schema.model_json_schema(),
    }
    for name, schema in [("post", Post), ("search", Search)]
]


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


def search(cur, run, args):
    try:
        filters = Search.model_validate(args)
        where, params = compile_filter(
            run, query=filters.query, types=filters.types, note_id=filters.note_id
        )
    except ValueError:
        return error("INVALID_QUERY", "Supply valid filters and pagination")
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


def close_claims(cur, run, now):
    cur.execute(
        """UPDATE notes SET state='closed',version=version+1
                   WHERE run_id=%s AND type='CLAIM' AND state='visible'""",
        (run,),
    )
    cur.execute(
        """INSERT INTO revisions(run_id,note_id,version,cause,at_ms,content,detail)
                   SELECT run_id,note_id,version,'stop',%s,content,detail FROM notes
                   WHERE run_id=%s AND type='CLAIM' AND state='closed'""",
        (now, run),
    )

"""MCP server exposing the trip data to agents (Claude, ChatGPT, ...).

Every tool here is a thin wrapper around app.services.trip_service — the
exact same logic the REST routers use, so the page and any agent editing
through MCP always see a consistent trip.

Built on mcp>=2.0's MCPServer (the v2 rename of FastMCP). Mounted at the
FastAPI app's root by app.main (see build_mcp_inner_app's docstring for why
it's the root mount, not a /mcp sub-mount). Authorization is real OAuth 2.1
(see app/oauth/provider.py) — Claude Desktop, the Claude mobile app, and
ChatGPT all expect that for a remote MCP server, and none of them accept a
plain static bearer token. The REST API's separate AUTH_TOKEN check (for
page edits) is untouched; this is scoped to the MCP surface only.
"""
from typing import Any

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.mcpserver import MCPServer

from . import edit_context, versioning
from .config import PUBLIC_BASE_URL
from .oauth.provider import TripOAuthProvider, handle_consent
from .services import trip_service

RESTORE_ITEM_FN = {
    "days": lambda item: trip_service.add_day(item, op="restore_item"),
    "checklist": lambda item: trip_service.restore_checklist_item(item),
    "expenses": lambda item: trip_service.add_expense(item, op="restore_item"),
    "bookings": lambda item: trip_service.add_booking(item, op="restore_item"),
    "documents": lambda item: trip_service.add_document(item, op="restore_item"),
    "journal": lambda item: trip_service.add_journal_entry(item, op="restore_item"),
}

RESOURCE_URL = f"{PUBLIC_BASE_URL}/mcp"

oauth_provider = TripOAuthProvider(base_url=PUBLIC_BASE_URL, resource_url=RESOURCE_URL)

mcp = MCPServer(
    "trip-planner",
    instructions=(
        "Tools for reading and editing a family road-trip itinerary: trip meta, budget "
        "config, day-by-day timetable (with a planned/visited/skipped status per stop), "
        "food/stay/fuel/variant/notes reference tables, a packing checklist, an expense "
        "log, hotel bookings, a per-person shelf of ID document links, and a trip journal of "
        "what actually happened each day (short bullets). Call get_trip() "
        "first to see the whole plan before editing. Nothing is ever destroyed: every edit "
        "(including deletes) becomes a new version, and every mutating tool takes an "
        "optional `message` explaining the change, shown in the trip's History. Use "
        "list_versions/get_version/restore_version to browse and roll back a whole "
        "resource, or list_recently_deleted/restore_deleted_item to bring back one deleted "
        "day/checklist item/expense/booking/document/journal entry without touching anything else."
    ),
    auth_server_provider=oauth_provider,
    auth=AuthSettings(
        issuer_url=PUBLIC_BASE_URL,
        resource_server_url=RESOURCE_URL,
        client_registration_options=ClientRegistrationOptions(enabled=True),
        revocation_options=RevocationOptions(enabled=True),
        validate_token_resource=True,
    ),
)


@mcp.custom_route("/consent", methods=["GET", "POST"])
async def consent_route(request):
    return await handle_consent(request)


@mcp.tool()
def get_trip() -> dict:
    """Return the entire trip: meta, budget, all days, reference tables, checklist."""
    return trip_service.get_trip()


@mcp.tool()
def get_day(n: str) -> dict:
    """Get one day by its id, e.g. 'Day 1' or 'Return'."""
    return trip_service.get_day(n)


@mcp.tool()
def update_day(n: str, patch: dict[str, Any], message: str | None = None) -> dict:
    """Merge `patch` into the day with id `n` (e.g. {"title": "..."} or
    {"tl": [...]} to replace the whole timetable). Only given keys change;
    set a key to null to delete it (the day's own "n" can't be deleted).
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_day(n, patch)


@mcp.tool()
def add_day(day: dict[str, Any], message: str | None = None) -> dict:
    """Append a new day to the end of the list. Must include a unique "n"
    (e.g. "Day 9"). To insert it somewhere else, follow up with reorder_days
    to fix the ordering. To bring back a day that was just deleted, prefer
    restore_deleted_item over re-typing it by hand. `message` is an optional
    note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_day(day)


@mcp.tool()
def delete_day(n: str, message: str | None = None) -> dict:
    """Remove the day with id `n`. Nothing is actually destroyed — it can be
    brought back with restore_deleted_item("days", n). `message` is an
    optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.delete_day(n)
    return {"ok": True}


@mcp.tool()
def reorder_days(order: list[str], message: str | None = None) -> list[dict]:
    """Reorder days. `order` must list every existing day id exactly once."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.reorder_days(order)


@mcp.tool()
def set_timetable_status(day_n: str, index: int, status: str, message: str | None = None) -> dict:
    """Mark one timetable entry (by its 0-based index within that day) as
    "planned", "visited", or "skipped"."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.set_timetable_status(day_n, index, status)


@mcp.tool()
def get_meta() -> dict:
    """Get the trip title, kicker, subtitle and headline pills."""
    return trip_service.get_meta()


@mcp.tool()
def update_meta(patch: dict[str, Any], message: str | None = None) -> dict:
    """Merge `patch` into the trip meta (title/kicker/sub/pills/startDate/
    endDate — dates as YYYY-MM-DD). Set a key to null to delete it. `message`
    is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_meta(patch)


@mcp.tool()
def get_budget() -> dict:
    """Get vehicle options, fuel prices, and the budget calculator's defaults."""
    return trip_service.get_budget()


@mcp.tool()
def update_budget(patch: dict[str, Any], message: str | None = None) -> dict:
    """Merge `patch` into the budget config (vehicle/prices/legs). Set a key
    (including inside "prices" or "prices.defaults") to null to delete it.
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_budget(patch)


@mcp.tool()
def get_reference(section: str) -> Any:
    """Get one reference section: food, stays, fuelStops, variants, notes,
    sources, photoUrls, or photoWiki."""
    return trip_service.get_reference(section)


@mcp.tool()
def update_reference(section: str, data: Any, message: str | None = None) -> Any:
    """Replace one reference section wholesale with `data`. `section` is one
    of: food, stays, fuelStops, variants, notes, sources, photoUrls, photoWiki.
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_reference(section, data)


@mcp.tool()
def get_checklist() -> list[dict]:
    """Get the packing checklist."""
    return trip_service.get_checklist()


@mcp.tool()
def add_checklist_item(text: str, message: str | None = None) -> dict:
    """Add a new packing checklist item."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_checklist_item(text)


@mcp.tool()
def set_checklist_item_done(item_id: str, done: bool, message: str | None = None) -> dict:
    """Tick or untick a checklist item by its id."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.set_checklist_item(item_id, {"done": done})


@mcp.tool()
def remove_checklist_item(item_id: str, message: str | None = None) -> dict:
    """Remove a checklist item by its id. Nothing is actually destroyed — it
    can be brought back with restore_deleted_item("checklist", item_id).
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.remove_checklist_item(item_id)
    return {"ok": True}


@mcp.tool()
def list_expenses(paid_by: str | None = None, day_ref: str | None = None) -> list[dict]:
    """List logged expenses, optionally filtered by who paid or which day."""
    return trip_service.list_expenses(paid_by=paid_by, day_ref=day_ref)


@mcp.tool()
def add_expense(
    date: str,
    amount: float,
    paidBy: str,
    currency: str = "INR",
    sharedBy: list[str] | None = None,
    category: str | None = None,
    note: str | None = None,
    dayRef: str | None = None,
    message: str | None = None,
) -> dict:
    """Log an expense: date (YYYY-MM-DD), amount, who paid, and optionally
    currency, who shares it, a category, a note, and which day it belongs to.
    `sharedBy` lists the travellers the cost is split between (e.g.
    ["Vikrant", "Aayush"]); leave it out to split it evenly across everyone
    on the trip. The payer doesn't have to be in it. `message` is
    a separate optional note on *why*, shown in the trip's History (not the
    same as `note`, which is part of the expense record itself)."""
    entry = {"date": date, "amount": amount, "paidBy": paidBy, "currency": currency}
    if sharedBy is not None:
        entry["sharedBy"] = sharedBy
    if category is not None:
        entry["category"] = category
    if note is not None:
        entry["note"] = note
    if dayRef is not None:
        entry["dayRef"] = dayRef
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_expense(entry)


@mcp.tool()
def delete_expense(expense_id: str, message: str | None = None) -> dict:
    """Delete a logged expense by its id. Nothing is actually destroyed — it
    can be brought back with restore_deleted_item("expenses", expense_id).
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.delete_expense(expense_id)
    return {"ok": True}


@mcp.tool()
def list_bookings() -> list[dict]:
    """List hotel bookings: hotel, city, check-in/out dates, confirmed/
    pending status, confirmation number, notes, and any uploaded receipts."""
    return trip_service.list_bookings()


@mcp.tool()
def add_booking(
    hotel: str,
    city: str,
    checkIn: str | None = None,
    checkOut: str | None = None,
    status: str = "pending",
    confirmationNumber: str | None = None,
    notes: str | None = None,
    message: str | None = None,
) -> dict:
    """Add a hotel booking. `status` is "pending" or "confirmed". Dates are
    YYYY-MM-DD. `message` is an optional note on why, shown in the trip's
    History."""
    entry: dict[str, Any] = {"hotel": hotel, "city": city, "status": status}
    if checkIn is not None:
        entry["checkIn"] = checkIn
    if checkOut is not None:
        entry["checkOut"] = checkOut
    if confirmationNumber is not None:
        entry["confirmationNumber"] = confirmationNumber
    if notes is not None:
        entry["notes"] = notes
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_booking(entry)


@mcp.tool()
def update_booking(booking_id: str, patch: dict[str, Any], message: str | None = None) -> dict:
    """Merge `patch` into the booking with this id (e.g. {"status": "confirmed"}).
    Set a key to null to delete it. `message` is an optional note on why,
    shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_booking(booking_id, patch)


@mcp.tool()
def delete_booking(booking_id: str, message: str | None = None) -> dict:
    """Delete a hotel booking by its id. Nothing is actually destroyed — it
    can be brought back with restore_deleted_item("bookings", booking_id).
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.delete_booking(booking_id)
    return {"ok": True}


@mcp.tool()
def list_documents() -> list[dict]:
    """List the per-person shelf of ID document links (passport, Aadhaar,
    etc.) kept for sharing with hotels at check-in."""
    return trip_service.list_documents()


@mcp.tool()
def add_document(person: str, label: str, url: str, message: str | None = None) -> dict:
    """Record one person's ID document as a link (this tool doesn't accept
    file uploads — host the file somewhere and pass its URL). `label` is a
    short name like "Passport" or "Aadhaar". `message` is an optional note
    on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_document({"person": person, "label": label, "url": url, "name": label})


@mcp.tool()
def delete_document(document_id: str, message: str | None = None) -> dict:
    """Delete an ID document by its id. Nothing is actually destroyed — it
    can be brought back with restore_deleted_item("documents", document_id).
    `message` is an optional note on why, shown in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.delete_document(document_id)
    return {"ok": True}


@mcp.tool()
def list_journal() -> list[dict]:
    """List trip journal entries (one per day, oldest first): what actually
    happened, as short bullets with optional time, place and kind."""
    return trip_service.list_journal()


@mcp.tool()
def add_journal_entry(
    date: str,
    bullets: list[Any],
    title: str | None = None,
    dayRef: str | None = None,
    highlight: str | None = None,
    message: str | None = None,
) -> dict:
    """Add one day to the trip journal. `date` is YYYY-MM-DD; `title` is a
    short line like "Delhi → Jaipur → Pushkar"; `dayRef` optionally names the
    itinerary day it maps to (e.g. "Day 1"); `highlight` is the best bit of
    the day. Bullets are kept in the order given; each is {"text", "time"?,
    "place"?, "kind"?} (a plain string also works). `kind` picks the icon:
    travel, food, coffee, sight, stay, shop, fun, or note (default); `time`
    is free text like "06:30" or "~2am". `message` is an optional
    note on why, shown in the trip's History."""
    entry: dict[str, Any] = {"date": date, "bullets": bullets}
    for key, val in (("title", title), ("dayRef", dayRef), ("highlight", highlight)):
        if val is not None:
            entry[key] = val
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_journal_entry(entry)


@mcp.tool()
def add_journal_bullets(entry_id: str, bullets: list[Any], message: str | None = None) -> dict:
    """Append bullets to the end of an existing journal entry (by its id, see
    list_journal). Same bullet shape as add_journal_entry."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.add_journal_bullets(entry_id, bullets)


@mcp.tool()
def update_journal_entry(entry_id: str, patch: dict[str, Any], message: str | None = None) -> dict:
    """Merge `patch` into a journal entry (e.g. {"title": ...} or a full
    replacement {"bullets": [...]}). Set a key to null to remove it. Nothing
    is destroyed; every edit is a version in the trip's History."""
    with edit_context.editing(actor="Claude", message=message):
        return trip_service.update_journal_entry(entry_id, patch)


@mcp.tool()
def delete_journal_entry(entry_id: str, message: str | None = None) -> dict:
    """Delete a journal entry by id. It can be brought back with
    restore_deleted_item("journal", entry_id)."""
    with edit_context.editing(actor="Claude", message=message):
        trip_service.delete_journal_entry(entry_id)
    return {"ok": True}


@mcp.tool()
def list_versions(resource: str, limit: int = 20) -> list[dict]:
    """List recent versions of one resource (meta, budget, days, reference,
    checklist, expenses, bookings, documents, or journal), newest first — version
    number, timestamp, actor, what changed, and any message. Use get_version
    to see a version's full content, or restore_version to roll back to one."""
    return versioning.list_history(resource, limit=limit)


@mcp.tool()
def get_version(resource: str, version: int) -> Any:
    """Get one version's full content, as it was at that point."""
    return versioning.get_snapshot(resource, version)


@mcp.tool()
def restore_version(resource: str, version: int, message: str | None = None) -> Any:
    """Roll `resource` back to a past version's full content. This creates a
    new version rather than erasing anything in between — restoring is just
    another edit. If you only want to bring back one deleted day/checklist
    item/expense without touching unrelated edits made since, use
    restore_deleted_item instead."""
    with edit_context.editing(actor="Claude", message=message):
        snapshot = versioning.get_snapshot(resource, version)
        return trip_service.restore_resource(resource, snapshot)


@mcp.tool()
def list_recently_deleted() -> list[dict]:
    """List every individually deleted day, checklist item, expense, booking,
    and document that isn't currently in the trip — each with its last-known
    content and when/who deleted it. Restore one with restore_deleted_item."""
    rows = []
    for resource in RESTORE_ITEM_FN:
        rows.extend({"resource": resource, **row} for row in versioning.find_deleted_items(resource))
    rows.sort(key=lambda r: r["deletedAt"], reverse=True)
    return rows


@mcp.tool()
def restore_deleted_item(resource: str, item_id: str, message: str | None = None) -> dict:
    """Bring back one deleted item by resource ("days", "checklist",
    "expenses", "bookings", "documents", or "journal") and its id (a day's `n`,
    or a checklist/expense/booking/document/journal `id` — see list_recently_deleted).
    Fails if something new has since reused that id."""
    if resource not in RESTORE_ITEM_FN:
        raise ValueError(f"{resource!r} has no per-item trash (not a collection)")
    for row in versioning.find_deleted_items(resource):
        if str(row["id"]) == item_id:
            with edit_context.editing(actor="Claude", message=message):
                return RESTORE_ITEM_FN[resource](row["content"])
    raise LookupError(f"No deleted item {item_id!r} in {resource!r}")


def build_mcp_inner_app():
    """The raw MCP Starlette app. Its `.router.lifespan_context` must be
    entered by the parent FastAPI app's own lifespan — mounting a sub-app
    does NOT forward lifespan events to it, and the MCP session manager only
    starts inside that lifespan. See app/main.py.

    `host="0.0.0.0"` (matching how uvicorn actually binds) is required: the
    SDK auto-enables DNS-rebinding protection — rejecting any request whose
    Host header isn't localhost/127.0.0.1 — whenever this defaults to
    "127.0.0.1". That's fine on localhost, but it 401s every request once
    deployed behind a real hostname (e.g. Railway).

    `streamable_http_path="/mcp"`, mounted at the FastAPI app's *root* (not
    under a /mcp sub-mount) in app/main.py: the OAuth routes this app also
    carries (/authorize, /token, /register, /.well-known/oauth-authorization-
    server) are registered at the paths `AuthSettings.issuer_url` implies —
    RFC 8414 discovery expects those directly off the issuer's origin, not
    nested under an extra path segment. Keeping the MCP tool endpoint itself
    at /mcp this way means its external URL is unchanged."""
    return mcp.streamable_http_app(streamable_http_path="/mcp", host="0.0.0.0")

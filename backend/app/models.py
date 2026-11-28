from typing import Any, Literal

from pydantic import BaseModel, Field


class Meta(BaseModel):
    title: str
    kicker: str
    sub: str
    pills: list[str] = []
    startDate: str | None = None
    endDate: str | None = None


class VehicleOption(BaseModel):
    id: str
    label: str
    kmpl: float


class PriceDefaults(BaseModel):
    pax: int
    nights: int
    hotelPerNight: float
    foodPerPersonDay: float
    tolls: float
    entriesPerPerson: float
    campPerPerson: float
    misc: float


class Prices(BaseModel):
    petrolDelhi: float
    petrolRajasthan: float
    blended: float
    defaults: PriceDefaults


class Budget(BaseModel):
    vehicle: list[VehicleOption]
    prices: Prices
    legs: list[list[Any]] = []


class Alert(BaseModel):
    type: str
    html: str


class TimetableEntry(BaseModel):
    time: str
    what: str
    desc: str | None = None
    key: bool = False
    status: Literal["planned", "visited", "skipped"] = "planned"


class Day(BaseModel):
    n: str
    title: str
    wd: str | None = None
    km: int | None = None
    load: str | None = None
    star: bool = False
    stat: str | None = None
    map: str | None = None
    photos: list[str] = []
    alerts: list[Alert] = []
    tl: list[TimetableEntry] = []
    logistics: list[list[str]] = []


class Variant(BaseModel):
    name: str
    km: int
    how: str
    tradeoff: str


class NoteBlock(BaseModel):
    h: str
    items: list[str]


class Reference(BaseModel):
    food: list[list[Any]] = []
    stays: list[list[Any]] = []
    fuelStops: list[list[Any]] = []
    variants: list[Variant] = []
    notes: list[NoteBlock] = []
    sources: list[str] = []
    photoUrls: dict[str, str] = {}
    photoWiki: dict[str, list[str]] = {}


class ChecklistItem(BaseModel):
    id: str
    text: str
    done: bool = False


class Expense(BaseModel):
    id: str | None = None
    date: str
    amount: float
    currency: str = "INR"
    paidBy: str
    # Who shares this expense. Omitted/None means everyone on the trip, so
    # expenses logged before this field existed keep splitting evenly.
    sharedBy: list[str] | None = None
    category: str | None = None
    note: str | None = None
    dayRef: str | None = None


class StatusUpdate(BaseModel):
    status: Literal["planned", "visited", "skipped"]


class Receipt(BaseModel):
    url: str
    name: str


class Booking(BaseModel):
    id: str | None = None
    hotel: str
    city: str
    checkIn: str | None = None
    checkOut: str | None = None
    status: Literal["pending", "confirmed"] = "pending"
    confirmationNumber: str | None = None
    notes: str | None = None
    receipts: list[Receipt] = []


class IdDocument(BaseModel):
    id: str | None = None
    person: str
    label: str
    url: str
    name: str
    uploadedAt: str | None = None




class JournalBullet(BaseModel):
    text: str
    time: str | None = None    # free text, e.g. "06:30" or "~2am"
    place: str | None = None
    kind: Literal["travel", "food", "coffee", "sight", "stay", "shop", "fun", "note"] = "note"


class JournalEntry(BaseModel):
    """What actually happened on one day of the trip — a short list of
    bullets, separate from the planned timetable on Day."""
    id: str | None = None
    date: str                  # YYYY-MM-DD
    title: str | None = None   # e.g. "Delhi → Jaipur → Pushkar"
    dayRef: str | None = None  # the itinerary day it maps to, e.g. "Day 1"
    highlight: str | None = None
    bullets: list[JournalBullet] = []

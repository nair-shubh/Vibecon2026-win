"""Go Live calling rules: person timezone from the number, 8am–9pm local window, one call per person per local day, open slots."""
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
import phonenumbers
from phonenumbers import timezone as pn_tz

WINDOW_START, WINDOW_END = 8, 21
FALLBACK_TZ = "America/New_York"


def tz_for(e164: str | None, owner_e164: str | None = None) -> ZoneInfo:
    for num in (e164, owner_e164):
        try:
            zones = [z for z in pn_tz.time_zones_for_number(phonenumbers.parse(num or "")) if z != "Etc/Unknown"]
        except phonenumbers.NumberParseException:
            zones = []
        if zones:
            return ZoneInfo(zones[0])
    return ZoneInfo(FALLBACK_TZ)


def next_allowed(at: datetime, tz: ZoneInfo, last_call_day: str | None) -> datetime:
    """Earliest moment >= at that is inside 8am–9pm local and not on a local day the person was already called."""
    local = at.astimezone(tz)
    day = local.date()
    if local.hour >= WINDOW_END or local.date().isoformat() == last_call_day:
        day = day + timedelta(days=1)
        local = datetime.combine(day, time(WINDOW_START), tz)
    elif local.hour < WINDOW_START:
        local = datetime.combine(day, time(WINDOW_START), tz)
    return local.astimezone(at.tzinfo)


def can_call_now(at: datetime, tz: ZoneInfo, last_call_day: str | None) -> bool:
    return next_allowed(at, tz, last_call_day) <= at


OWNER_DAILY_CAP = 10


def is_owner_row(p: dict, owner_e164: str | None) -> bool:
    """The owner's own "Add me" row: same E.164 as the signup cell (compared server-side)."""
    return bool(owner_e164) and p.get("source") == "me" and p.get("phone_e164") == owner_e164


def owner_calls_today(p: dict, at: datetime, tz: ZoneInfo) -> int:
    return p.get("owner_count", 0) if p.get("owner_day") == at.astimezone(tz).date().isoformat() else 0


def may_call(p: dict, owner_e164: str | None, at: datetime) -> bool:
    """Owner self-test row: no window / 1-per-day rule, but at most 10 calls per local day. Everyone else: every rule."""
    tz = tz_for(p["phone_e164"], owner_e164)
    if is_owner_row(p, owner_e164):
        return owner_calls_today(p, at, tz) < OWNER_DAILY_CAP
    return can_call_now(at, tz, p.get("last_call_day"))


def slot_label(key: str) -> str:
    d = datetime.fromisoformat(key)
    h = d.hour % 12 or 12
    return f"{d.strftime('%a %b')} {d.day}, {h}{'am' if d.hour < 12 else 'pm'}"


def open_slots(weekly: dict, tz: ZoneInfo, at: datetime, taken: set) -> list:
    """1-hour slots for the next 7 days inside the open times, in the owner's local time, minus booked ones."""
    out, local_now = [], at.astimezone(tz)
    for i in range(8):
        day = local_now.date() + timedelta(days=i)
        for a, b in weekly.get(day.strftime("%A").lower()) or []:
            start, end = int(a[:2]), (24 if b == "24:00" else int(b[:2]))
            for h in range(start, end):
                if h + 1 > end:
                    continue
                dt = datetime.combine(day, time(h), tz)
                key = dt.strftime("%Y-%m-%dT%H:00")
                if dt > local_now + timedelta(hours=1) and dt < local_now + timedelta(days=7) and key not in taken:
                    out.append(key)
    return out

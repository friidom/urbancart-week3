"""T3: parse the POS values. Every function raises ValueError for a value it can't accept."""
from __future__ import annotations
import re 
import datetime as dt
from decimal import Decimal
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tashkent")


def parse_sold_at(text: str) -> dt.datetime:
    """'2026-12-05 14:40:47', '05.12.2026 14:40:47' (Tashkent), '2026-12-05T09:40:47Z',
    '2026-12-05T14:40:47+05:00'  ->  timezone-aware datetime in Asia/Tashkent."""
    # strptime also accepts '2026-12-5 9:05:00', so check the exact format first
    local = r"(\d{4}-\d\d-\d\d|\d\d\.\d\d\.\d{4}) \d\d:\d\d:\d\d"
    with_zone = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:?\d\d)"
    if re.fullmatch(f"{local}|{with_zone}", text) is None:
        raise ValueError(f"bad timestamp: {text}")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M:%S"):
        try:
            return dt.datetime.strptime(text, fmt).replace(tzinfo=TZ)
        except ValueError:
            pass
    return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ)


def business_date_of(ts: dt.datetime) -> dt.date:
    """The business day of a timestamp: it runs from 04:00 to 03:59:59 next day, Tashkent time."""
    local = ts.astimezone(TZ)
    return (local - dt.timedelta(hours=4)).date()


def parse_decimal(text: str) -> Decimal:
    """'12500' -> 12500, '0,848' -> 0.848, '-2' -> -2. Anything else -> ValueError."""
    if re.fullmatch(r"-?\d+([.,]\d+)?", text) is None:
        raise ValueError(f"bad number: {text}")
    return Decimal(text.replace("," , "."))
    

def parse_qty(text: str, unit: str) -> Decimal:
    """Not 0; a whole number when unit == 'pcs'. Negative = refund."""
    value = parse_decimal(text)
    if value == 0:
        raise ValueError(f"bad qty: {text}")
    if unit == "pcs" and (value % 1) != 0:
        raise ValueError(f"bad qty: {text}")
    return value

def parse_price(text: str) -> Decimal:
    """Greater than 0."""
    value = parse_decimal(text)
    if value <= 0:
        raise ValueError(f"bad price: {text}")
    return value


def parse_discount(text: str) -> Decimal:
    """'' -> 0, '0.15' / '0,15' / '15%' -> 0.15. Must be >= 0 and < 1."""
    if text == "":
        return Decimal("0")
    if text.endswith("%"):
        value = parse_decimal(text[:-1]) / 100
    else:
        value = parse_decimal(text)
    if value >= 1 or value < 0:
        raise ValueError(f"bad discount: {text}")
    return value
    


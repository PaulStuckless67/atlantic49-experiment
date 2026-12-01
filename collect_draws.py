import json
import re
import os
import urllib.request
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo

ARCHIVE = Path("draws.json")
START = date(2026, 12, 2)
ATLANTIC = ZoneInfo("America/Halifax")

URL = (
    "https://www.alc.ca/services/"
    "WinningNumbersServlet?game=Atlantic49&date="
)


def official_date(value):
    match = re.fullmatch(
        r"/Date\((\d+)([+-])(\d{2})(\d{2})\)/",
        value
    )
    if not match:
        raise ValueError("Invalid official timestamp")

    milliseconds, sign, hours, minutes = match.groups()
    offset = timedelta(
        hours=int(hours), minutes=int(minutes)
    )
    if sign == "-":
        offset = -offset

    return datetime.fromtimestamp(
        int(milliseconds) / 1000,
        timezone(offset)
    ).date()


def validate(record):
    day = date.fromisoformat(record["date"])
    numbers = record["numbers"]
    bonus = record["bonus"]

    if day < START or day.weekday() not in (2, 5):
        raise ValueError("Invalid draw date")

    if not isinstance(numbers, list) or len(numbers) != 6:
        raise ValueError("Invalid winning numbers")

    all_numbers = numbers + [bonus]

    if any(type(n) is not int or not 1 <= n <= 49
           for n in all_numbers):
        raise ValueError("Invalid number")

    if len(set(all_numbers)) != 7:
        raise ValueError("Duplicate number")


def retrieve(day):
    request = urllib.request.Request(
        URL + day.isoformat(),
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        data = json.load(response)

    if data["game"] != "Atlantic49":
        raise ValueError("Incorrect game")

    if official_date(data["draw_date"]) != day:
        raise ValueError("Incorrect returned draw date")

    record = {
        "date": day.isoformat(),
        "numbers": sorted(
            map(int, data["draw"]["winning_numbers"])
        ),
        "bonus": int(data["draw"]["bonus_number"])
    }

    validate(record)
    return record


def main():
    records = json.loads(ARCHIVE.read_text())

    if not isinstance(records, list):
        raise ValueError("Invalid archive")

    existing = set()

    for record in records:
        validate(record)

        if record["date"] in existing:
            raise ValueError("Duplicate archived draw")

        existing.add(record["date"])

    now = datetime.now(ATLANTIC)
    day = START
    added = 0
    pending = 0

    while day <= now.date():
        eligible = datetime(
            day.year, day.month, day.day,
            23, 30, tzinfo=ATLANTIC
        ) + timedelta(minutes=30)

        if (
            day.weekday() in (2, 5)
            and now >= eligible
            and day.isoformat() not in existing
        ):
            try:
                record = retrieve(day)
                records.append(record)
                existing.add(record["date"])
                added += 1
                print("COLLECTED:", day)

            except Exception as error:
                pending += 1
                print("PENDING:", day, str(error))

        day += timedelta(days=1)

    if added:
        records.sort(key=lambda r: r["date"])

        temporary = ARCHIVE.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(records, indent=2) + "\n"
        )
        os.replace(temporary, ARCHIVE)

    print("NEW DRAWS:", added)
    print("PENDING DRAWS:", pending)
    print("TOTAL ARCHIVED:", len(records))
    print("COLLECTION COMPLETE")


if __name__ == "__main__":
    main()

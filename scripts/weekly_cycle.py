#!/usr/bin/env python3
"""Weekly watchdog identity: Monday through Sunday in Europe/Paris."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import argparse
import json
import re
import sys

PARIS = ZoneInfo("Europe/Paris")

def cycle_start(day: date) -> date:
    return day - timedelta(days=day.weekday())

def select_cycle_release(releases: list[dict], day: date) -> str:
    candidates = []
    for item in releases:
        tag = item.get("tagName")
        if not isinstance(tag, str) or not re.fullmatch(r"a4c-v2-shared-\d{8}T\d{6}Z-[1-9]\d*", tag):
            continue
        if item.get("isDraft") is not False or item.get("isPrerelease") is not False:
            continue
        try:
            stamp = datetime.fromisoformat(item["publishedAt"].replace("Z", "+00:00"))
        except (KeyError, ValueError, AttributeError):
            continue
        if stamp.tzinfo is None:
            continue
        local = stamp.astimezone(PARIS).date()
        if cycle_start(day) <= local <= day:
            candidates.append((stamp, tag))
    return max(candidates)[1] if candidates else ""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(PARIS).date())
    args = parser.parse_args()
    print(select_cycle_release(json.load(sys.stdin), args.as_of))

"""Broadsign REST API helpers."""
import requests

BASE = "https://api.broadsign.com:10889/rest"

DAYS = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]
MINUTES_PER_DAY  = 24 * 60
MINUTES_PER_WEEK = 7  * MINUTES_PER_DAY


# ── minute-mask helpers ───────────────────────────────────────────────────────

def _time_to_minute(t: str) -> int:
    h, m, s = map(int, t.split(":"))
    return h * 60 + m


def opening_to_minute_mask(opening: str) -> str:
    """Return a 10 080-char binary string (0/1 per minute, Sun=0)."""
    mask = ["0"] * MINUTES_PER_WEEK
    for seg in opening.split("^"):
        seg = seg.strip()
        if not seg:
            continue
        parts = seg.split()
        if len(parts) != 3:
            raise ValueError(f"bad segment: {seg}")
        day, start, end = parts
        di = DAYS.index(day)
        s  = _time_to_minute(start)
        e  = _time_to_minute(end)
        base = di * MINUTES_PER_DAY
        if e <= s:
            for m in range(s, MINUTES_PER_DAY):
                mask[base + m] = "1"
            nb = ((di + 1) % 7) * MINUTES_PER_DAY
            for m in range(0, e):
                mask[nb + m] = "1"
        else:
            for m in range(s, e):
                mask[base + m] = "1"
    return "".join(mask)


def opening_to_day_ranges(opening: str) -> list:
    """Return list of 7 strings (Sun..Sat) with absolute-minute ranges."""
    days_ranges = [[] for _ in range(7)]
    for seg in opening.split("^"):
        seg = seg.strip()
        if not seg:
            continue
        parts = seg.split()
        if len(parts) != 3:
            raise ValueError(f"bad segment: {seg}")
        day, start, end = parts
        di    = DAYS.index(day)
        s_min = _time_to_minute(start)
        e_min = _time_to_minute(end) - 1
        block = (di - 1) % 7
        if e_min < s_min:
            days_ranges[di].append(f"{block*MINUTES_PER_DAY+s_min}-{(block+1)*MINUTES_PER_DAY}")
            nb = (di + 1) % 7
            nblock = (block + 1) % 7
            days_ranges[nb].append(f"{nblock*MINUTES_PER_DAY}-{nblock*MINUTES_PER_DAY+e_min}")
        else:
            days_ranges[di].append(f"{block*MINUTES_PER_DAY+s_min}-{block*MINUTES_PER_DAY+e_min}")
    return [",".join(r) if r else "" for r in days_ranges]


# ── API call wrappers ─────────────────────────────────────────────────────────

def _headers(token: str) -> dict:
    return {
        "accept": "application/json",
        "content-type": "application/json",
        "Authorization": f"Bearer {token}",
    }


def create_display_unit(token: str, name: str, address: str,
                        display_type_id: int, domain_id: int) -> dict:
    url  = f"{BASE}/display_unit/v12/add"
    body = {
        "name": name,
        "address": address,
        "display_unit_type_id": display_type_id,
        "domain_id": domain_id,
        "enforce_day_parts": False,
        "enforce_screen_controls": False,
        "bmb_host_id": 0,
        "container_id": 0,
        "geolocation": ""
    }
    r = requests.post(url, json=body, headers=_headers(token), timeout=30)
    r.raise_for_status()
    data = r.json()
    # v5 returns {"display_unit": [...]}
    items = data.get("display_unit") or data.get("display_units") or []
    if items:
        return items[0]
    return data  # fallback – return raw payload


def create_day_part(token: str, name: str, domain_id: int,
                    display_unit_id: int, opening: str) -> dict:
    url = f"{BASE}/day_part/v5/add"
    day_ranges = opening_to_day_ranges(opening)
    minute_mask = ";".join(r for r in day_ranges)
    body = {
        "name": name,
        "domain_id": domain_id,
        "parent_id": display_unit_id,
        "day_mask": 127,          # all days
        # "minute_mask": minute_mask,
        "weight": 0,
        "impressions_per_hour": 0,
        "end_date":"",
        "start_date":"",
        "virtual_end_date":"8000-12-31",
        "virtual_start_date":"1756-01-01",
        "end_time":"00:00:00",
        "start_time":"00:00:00"
    }
    r = requests.post(url, json=body, headers=_headers(token), timeout=30)
    r.raise_for_status()
    data = r.json()
    items = data.get("day_part") or data.get("day_parts") or []
    if items:
        return items[0]
    return data


def update_day_part(token: str, day_part_id: int, name: str, domain_id: int, opening: str) -> dict:
    url = f"{BASE}/day_part/v5"
    day_ranges = opening_to_day_ranges(opening)
    minute_mask = ";".join(r for r in day_ranges)
    body = {
        "active": True,
        "day_mask": 127,
        "domain_id": domain_id,
        "end_date": "",
        "end_time": "00:00:00",
        "id": day_part_id,
        "impressions_per_hour": 0,
        "minute_mask": minute_mask,
        "name": name,
        "start_date": "",
        "start_time": "00:00:00",
        "virtual_end_date": "8000-12-31",
        "virtual_start_date": "1756-01-01",
        "weight": 0
    }
    r = requests.put(url, json=body, headers=_headers(token), timeout=30)
    r.raise_for_status()
    data = r.json()
    items = data.get("day_part") or data.get("day_parts") or []
    if items:
        return items[0]
    return data


def create_frame(token: str, name: str, domain_id: int,
                 day_part_id: int, loop_policy_id: int) -> dict:
    url  = f"{BASE}/skin/v7/add"
    body = {
        "name": name,
        "domain_id": domain_id,
        "parent_id": day_part_id,
        "loop_policy_id": loop_policy_id,
        "geometry_type": 2,
        "height": 1080,
        "width": 1920,
        "screen_no": 1,
        "x": 0,
        "y": 0,
        "z": 0,
        "interactivity_timeout": 0,
        "interactivity_trigger_id": 0
    }
    r = requests.post(url, json=body, headers=_headers(token), timeout=30)
    r.raise_for_status()
    data = r.json()
    items = data.get("skin") or data.get("skins") or []
    if items:
        return items[0]
    return data

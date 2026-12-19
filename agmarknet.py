"""Indian wholesale (mandi) prices from Agmarknet via data.gov.in, read through our Cloudflare Worker (it holds the API key).

Result for world_prices: {"date": "...", "items": [{"spice","market","state","variety","date","modal_inr_quintal","min","max","inr_kg","usd_ton"}]}
Modal price is the typical traded price; min/max are only context. Prices are INR per quintal (100 kg) at the origin market,
so they are an origin-market price, NOT an FOB export price.
"""
from __future__ import annotations

import os
import statistics
from datetime import date, datetime

import requests

COMMODITIES = {  # Agmarknet name -> Persian label
    "Turmeric": "زردچوبه",
    "Dry Chillies": "فلفل قرمز خشک",
    "Ginger(Dry)": "زنجبیل خشک",
    "Black pepper": "فلفل سیاه",
    "Pepper ungarbled": "فلفل سیاه (آن‌گاربلد)",
}
KEY_MARKETS = {  # the origin markets that actually set the price (markets outside this list are ignored)
    "Turmeric": {"Nizamabad", "Erode", "Sangli", "Duggirala", "Salem", "Basmat", "Hingoli", "Warangal"},
    "Dry Chillies": {"Guntur", "Khammam", "Warangal", "Byadgi", "Kurnool", "Hubli"},
    "Ginger(Dry)": None,   # None = every market that reports
    "Black pepper": None,
    "Pepper ungarbled": None,
}
MAX_AGE_DAYS = 4
OUTLIER = 0.35  # a market further than this from the commodity median is a typing mistake or another grade


def _day(s: str) -> date | None:
    for f in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).date()
        except (ValueError, TypeError):
            pass
    return None


def parse(records: list[dict], commodity: str, usd_per_inr: float, today: date | None = None) -> list[dict]:
    today = today or date.today()
    keep = KEY_MARKETS.get(commodity)
    rows = []
    for r in records:
        d = _day(r.get("arrival_date", ""))
        try:
            modal, lo, hi = float(r["modal_price"]), float(r.get("min_price") or 0), float(r.get("max_price") or 0)
        except (KeyError, ValueError, TypeError):
            continue
        if not d or (today - d).days > MAX_AGE_DAYS or modal <= 0:
            continue
        if keep and r.get("market") not in keep:
            continue
        rows.append({"spice": COMMODITIES[commodity], "commodity": commodity, "market": r.get("market", ""), "state": r.get("state", ""),
                     "variety": r.get("variety", ""), "grade": r.get("grade", ""), "date": d.isoformat(),
                     "modal_inr_quintal": modal, "min": lo, "max": hi, "inr_kg": round(modal / 100, 2),
                     "usd_ton": round(modal * 10 * usd_per_inr, 1)})
    if len(rows) > 2:  # drop obvious outliers against the median of the same commodity
        med = statistics.median(x["modal_inr_quintal"] for x in rows)
        rows = [x for x in rows if abs(x["modal_inr_quintal"] / med - 1) <= OUTLIER] or rows
    return sorted(rows, key=lambda x: (x["date"], x["modal_inr_quintal"]), reverse=True)


def fetch(usd_per_inr: float, worker_url: str | None = None) -> dict | None:
    base = worker_url or os.environ.get("AGMARKNET_WORKER_URL", "")
    if not base or not usd_per_inr:
        return None
    items = []
    for com in COMMODITIES:
        try:
            r = requests.get(base, params={"commodity": com, "limit": 1000}, timeout=40)
            r.raise_for_status()
            items += parse(r.json().get("records", []), com, usd_per_inr)
        except Exception as e:  # one commodity down must not drop the others
            print(f"agmarknet {com}: {type(e).__name__}")
    return {"date": max(i["date"] for i in items), "items": items} if items else None

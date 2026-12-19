"""Seller asking prices from B2B marketplaces (ExportersIndia) -> robust statistics in INR/kg and USD/t.

These are ADVERTISED prices: they include organic/retail lots and wide "from-to" ranges, so we never show one listing as "the price".
We take the midpoint of every listing, drop obvious nonsense, and report the median and the 25th percentile (the competitive end).
If the site blocks the runner or changes its markup, fetch() returns None and the page simply shows no offers.
"""
from __future__ import annotations

import re
import statistics
from datetime import date

import requests
from bs4 import BeautifulSoup

PAGES = [  # (spice key, Persian label, url)
    ("turmeric", "زردچوبه", "https://www.exportersindia.com/indian-suppliers/turmeric-finger.htm"),
    ("pepper", "فلفل سیاه", "https://www.exportersindia.com/indian-suppliers/black-pepper.htm"),
]
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36", "Accept-Language": "en"}
PRICE = re.compile(r"Price:\s*(?:₹\s*)?([\d,]+(?:\.\d+)?)(?:\s*-\s*(?:₹\s*)?([\d,]+(?:\.\d+)?))?\s*/\s*(Kilogram|Kg|Quintal|Metric Ton|Ton|MT)\b", re.I)
TO_KG = {"kilogram": 1.0, "kg": 1.0, "quintal": 100.0, "metric ton": 1000.0, "ton": 1000.0, "mt": 1000.0}
MIN_LISTINGS = 5


def parse(text: str) -> list[float]:
    """INR per kg, one midpoint per listing."""
    out = []
    for m in PRICE.finditer(text):
        lo = float(m.group(1).replace(",", ""))
        hi = float(m.group(2).replace(",", "")) if m.group(2) else lo
        per_kg = (lo + hi) / 2 / TO_KG[m.group(3).lower()]
        if per_kg > 0:
            out.append(per_kg)
    return out


def stats(prices: list[float]) -> dict | None:
    if len(prices) < MIN_LISTINGS:
        return None
    med = statistics.median(prices)
    kept = [p for p in prices if med / 3 <= p <= med * 3]  # a typing mistake or a retail pack, not a bulk price
    if len(kept) < MIN_LISTINGS:
        return None
    q = statistics.quantiles(kept, n=4)
    return {"n": len(kept), "median": round(statistics.median(kept), 1), "p25": round(q[0], 1), "p75": round(q[2], 1)}


def fetch(usd_per_inr: float, get=requests.get) -> dict | None:
    if not usd_per_inr:
        return None
    items = []
    for key, fa, url in PAGES:
        try:
            r = get(url, headers=HEADERS, timeout=40)
            r.raise_for_status()
            text = BeautifulSoup(r.text, "html.parser").get_text(" ")
            st = stats(parse(text))
        except Exception as e:
            print(f"offers {key}: {type(e).__name__}")
            continue
        if st:
            items.append({"key": key, "spice": fa, "source": "ExportersIndia", **st,
                          "usd_ton_median": round(st["median"] * 1000 * usd_per_inr, 1), "usd_ton_p25": round(st["p25"] * 1000 * usd_per_inr, 1)})
    return {"date": date.today().isoformat(), "items": items} if items else None

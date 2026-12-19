import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from datetime import date
import agmarknet, build_site_data, fx_rate

REC = [
    {"state": "Telangana", "market": "Nizamabad", "variety": "Finger", "grade": "FAQ", "arrival_date": "17/12/2026", "min_price": "13000", "max_price": "15000", "modal_price": "14000"},
    {"state": "Tamil Nadu", "market": "Erode", "variety": "Finger", "grade": "FAQ", "arrival_date": "17/12/2026", "min_price": "12500", "max_price": "14800", "modal_price": "13800"},
    {"state": "Maharashtra", "market": "Sangli", "variety": "Finger", "grade": "FAQ", "arrival_date": "16/12/2026", "min_price": "13000", "max_price": "14500", "modal_price": "14200"},
    {"state": "Kerala", "market": "Kochi", "variety": "Finger", "grade": "FAQ", "arrival_date": "17/12/2026", "min_price": "1", "max_price": "1", "modal_price": "9000"},     # not a key market
    {"state": "Telangana", "market": "Nizamabad", "variety": "Old", "grade": "FAQ", "arrival_date": "01/11/2026", "min_price": "1", "max_price": "2", "modal_price": "9000"},  # too old
]

def test_agmarknet_parse():
    rows = agmarknet.parse(REC, "Turmeric", 0.0105, today=date(2026, 12, 18))
    assert [r["market"] for r in rows] == ["Nizamabad", "Sangli", "Erode"] or len(rows) == 3
    nz = next(r for r in rows if r["market"] == "Nizamabad")
    assert nz["inr_kg"] == 140.0 and abs(nz["usd_ton"] - 14000 * 10 * 0.0105) < 0.1
    assert all(r["market"] != "Kochi" for r in rows)

def test_build_rows_and_toman():
    data = {"inr_to_usd": 0.0105, "usd_per_ton": 2800, "pepper_usd_per_ton": 8200, "updated": "2026-12-18T10:00:00Z", "usd_toman": 270000,
            "world": {"ipc": {"date": "2026-12-18", "items": [{"name": "Viet Nam - Black Pepper 500 g/l", "name_fa": "فلفل سیاه ویتنام", "usd_ton": 6500}]},
                      "agmarknet": {"date": "2026-12-17", "items": [{"spice": "زردچوبه", "market": "Nizamabad", "state": "Telangana", "variety": "Finger", "date": "2026-12-17", "usd_ton": 1470}]}}}
    out = build_site_data.build(data, {"products": {}, "off": []})
    assert out["rate"] == 270000  # no fx block -> falls back to the single dollar quote
    kg = {r["source"]: r["toman_kg"] for r in out["rows"]}
    assert kg["IPC"] == round(6500 / 1000 * 270000) and kg["Agmarknet"] == round(1470 / 1000 * 270000)
    assert {r["kind"] for r in out["rows"]} == {"futures", "export", "origin"}


def test_offers_parse_real_page_text():
    import offers
    txt = ("Price: 140/ Kilogram  Price: 125 - 135/ KG  Price: 140 - 200/ kg  Price: 100 - 200/ Kilogram "
           "Price: 11,000 - 13,000/ Quintal  Price: 15,000 - 16,000/ Quintal  Price: 90 - 500/ Kilogram  Price: 2.71/ Kilogram  Price: 320 - 360/ kg")
    p = offers.parse(txt)
    assert len(p) == 9 and abs(p[4] - 120.0) < 1e-9 and abs(p[5] - 155.0) < 1e-9
    st = offers.stats(p)
    assert st["n"] == 8 and 100 < st["median"] < 200  # the 2.71 typo is dropped


def test_offers_stats_needs_enough_listings():
    import offers
    assert offers.stats([100, 120]) is None


def test_offers_rows_in_site_data():
    data = {"inr_to_usd": 0.0105, "usd_toman": 270000, "updated": "2026-12-18T10:00:00Z",
            "world": {"offers": {"date": "2026-12-18", "items": [{"key": "turmeric", "spice": "زردچوبه قلم", "n": 20, "median": 150, "p25": 130, "usd_ton_median": 1575, "usd_ton_p25": 1365}]}}}
    out = build_site_data.build(data, {"products": {}, "off": [], "landed": {"tons": 20}})
    offer = [r for r in out["rows"] if r["kind"] == "offer"]
    assert len(offer) == 2 and offer[0]["toman_kg"] == round(1575 / 1000 * 270000) and out["landed"] == {"tons": 20}

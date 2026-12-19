"""data.json (raw sources) -> site.json (what the page shows): the final dollar rate in toman + one flat list of spice price rows.

Every row keeps its own kind: "origin" (a market price in the producing country), "futures" (NCDEX exchange contract) or "export" (IPC FOB-style quote).
They are three different numbers and are never averaged together. usd_ton = USD per metric ton, toman_kg = toman per kilogram.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import fx_rate

SPICE_FA = {"turmeric": "زردچوبه", "pepper": "فلفل سیاه", "chilli": "فلفل قرمز", "ginger": "زنجبیل"}


def rows_from(data: dict) -> tuple[list[dict], list[dict]]:
    usd_inr = float(data.get("inr_to_usd") or 0)
    w = data.get("world") or {}
    rows, native = [], []

    def add(spice, source, kind, market, usd_ton, date, note=""):
        if usd_ton and usd_ton > 0:
            rows.append({"spice": spice, "source": source, "kind": kind, "market": market, "usd_ton": round(usd_ton, 1), "date": date, "note": note})

    upd = (data.get("updated") or "")[:10]
    add(SPICE_FA["turmeric"], "NCDEX", "futures", "قرارداد آتی (Farmer Polished)", data.get("usd_per_ton"), upd, "قیمت آتی بورس، نه FOB")
    add(SPICE_FA["pepper"], "NCDEX", "futures", "قرارداد آتی", data.get("pepper_usd_per_ton"), upd, "قیمت آتی بورس، نه FOB")
    for i in (w.get("ipc") or {}).get("items", []):
        add(i.get("name_fa") or i["name"], "IPC", "export", "قیمت صادراتی روز", i["usd_ton"], w["ipc"]["date"], "FOB-style؛ مبنای تحویل را در گزارش IPC ببینید")
    for i in (w.get("spices_board") or {}).get("items", []):
        add(i["spice"], "Spices Board", "origin", i.get("market_fa") or i["market"], i["usd_ton"], w["spices_board"]["date"], i.get("grade_fa", ""))
    for i in (w.get("spices_weekly") or {}).get("items", []):
        add(i["spice"], "Spices Board (هفتگی)", "origin", i["market"], i["inr_kg"] * 1000 * usd_inr, w["spices_weekly"]["date"])
    for i in (w.get("agmarknet") or {}).get("items", []):
        add(i["spice"], "Agmarknet", "origin", f"{i['market']} ({i['state']})", i["usd_ton"], i["date"], f"قیمت غالب (modal)؛ {i.get('variety','')}".strip("؛ "))
    for i in (w.get("offers") or {}).get("items", []):
        add(i["spice"], "ExportersIndia", "offer", f"آگهی فروشندگان: میانه {i['n']} آگهی", i["usd_ton_median"], w["offers"]["date"], "قیمت درخواستی فروشنده، شامل ارگانیک/خرد؛ نه قیمت معامله")
        add(i["spice"], "ExportersIndia", "offer", "آگهی فروشندگان: ارزان‌ترین ۲۵٪", i["usd_ton_p25"], w["offers"]["date"], "سرِ رقابتی آگهی‌ها")
    for i in (w.get("arm_pk") or {}).get("items", []):
        native.append({"spice": i["commodity"], "source": "ARM پاکستان", "market": i["market_fa"], "price": f"{i['kg_min']:g}–{i['kg_max']:g} روپیه پاکستان/کیلو", "date": i["date"]})
    for i in (w.get("govi") or {}).get("items", []):
        native.append({"spice": i["spice"], "source": "Govi Saviya", "market": i.get("market_fa", ""), "price": f"{i['lkr_kg']:g} روپیه سریلانکا/کیلو", "date": i["date"]})
    return rows, native


def build(data: dict, cfg: dict) -> dict:
    fx = fx_rate.compute(data.get("fx"), cfg)
    rate = fx.get("rate") or data.get("usd_toman") or 0
    rows, native = rows_from(data)
    for r in rows:
        r["toman_kg"] = round(r["usd_ton"] / 1000 * rate) if rate else None
    return {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "rate": round(rate) if rate else None,
            "rate_parts": {k: (round(v) if v else None) for k, v in fx["est"].items()}, "rate_dropped": fx["dropped"],
            "inr_to_usd": data.get("inr_to_usd"), "rows": rows, "native": native, "landed": cfg.get("landed")}


def main() -> None:
    data = json.loads(Path("data.json").read_text(encoding="utf-8"))
    cfg, _ = fx_rate.load_config()
    Path("site.json").write_text(json.dumps(build(data, cfg), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

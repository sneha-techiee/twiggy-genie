"""Validate and idempotently import the supplied restaurant catalog."""
from pathlib import Path
import json
import math
from decimal import Decimal

from backend.app.db import get_connection

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/1797832421911-twiggy_genie_v1/twiggy_genie_v1"
REQUIRED_R = {"id", "name", "city", "cuisine", "lat", "lng", "is_open", "price_band"}
REQUIRED_D = {"id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level", "allergens", "price", "prep_minutes"}

def load(name, required):
    path = DATA / name
    if not path.is_file():
        raise ValueError(f"Dataset file missing: {path}")
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"{name} must contain a JSON array of objects")
    seen = set()
    for row in rows:
        if required - row.keys():
            raise ValueError(f"{name} record missing {sorted(required-row.keys())}")
        if not isinstance(row["id"], str) or not row["id"] or row["id"] in seen:
            raise ValueError(f"Invalid or duplicate ID {row.get('id')!r} in {name}")
        seen.add(row["id"])
    return rows

def validate(rs, ds):
    if len(rs)!=120 or len(ds)!=3000: raise ValueError(f"Expected 120 restaurants and 3000 dishes; got {len(rs)} and {len(ds)}")
    if {r["id"] for r in rs}!={f"R{i:03}" for i in range(1,121)}: raise ValueError("Restaurant IDs must be exactly R001 through R120")
    if {d["id"] for d in ds}!={f"D{i:04}" for i in range(1,3001)}: raise ValueError("Dish IDs must be exactly D0001 through D3000")
    ids = {r["id"] for r in rs}
    for r in rs:
        if not all(isinstance(r[k], str) and r[k].strip() for k in ("name", "city", "cuisine")) or type(r["is_open"]) is not bool:
            raise ValueError(f"Invalid restaurant fields: {r['id']}")
        for k, lo, hi in (("lat", -90, 90), ("lng", -180, 180), ("rating", 0, 5), ("price_band", 1, 4)):
            if k in r and (isinstance(r[k], bool) or not isinstance(r[k], (int,float)) or not math.isfinite(r[k]) or not lo <= r[k] <= hi):
                raise ValueError(f"Invalid {k}: {r['id']}")
    for d in ds:
        if d["restaurant_id"] not in ids: raise ValueError(f"Unknown restaurant for dish {d['id']}")
        if d["veg_type"] not in {"veg", "egg", "nonveg"}: raise ValueError(f"Invalid veg_type: {d['id']}")
        if type(d["jain_friendly"]) is not bool or not isinstance(d["allergens"], list) or not all(isinstance(a,str) and a.strip() for a in d["allergens"]): raise ValueError(f"Invalid dish fields: {d['id']}")
        if type(d["spice_level"]) is not int or not 0 <= d["spice_level"] <= 5 or type(d["prep_minutes"]) is not int or d["prep_minutes"] < 0 or isinstance(d["price"],bool) or not isinstance(d["price"], (int,float)) or d["price"] < 0: raise ValueError(f"Invalid dish range: {d['id']}")

def main():
    rs, ds = load("restaurants.json", REQUIRED_R), load("dishes.json", REQUIRED_D)
    validate(rs, ds)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='dishes'::regclass AND conname='valid_spice_level'")
            check=cur.fetchone()
            if not check or "0" not in check[0] or "5" not in check[0]:
                raise RuntimeError("Database migration required before seeding: apply backend/migrations/001_catalog_zero_spice_and_second_confirmation.sql")
            cur.executemany("""INSERT INTO restaurants(id,name,city,cuisine,description,lat,lng,rating,open_hours,is_open,price_band) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET name=excluded.name,city=excluded.city,cuisine=excluded.cuisine,description=excluded.description,lat=excluded.lat,lng=excluded.lng,rating=excluded.rating,open_hours=excluded.open_hours,is_open=excluded.is_open,price_band=excluded.price_band""", [(r["id"],r["name"],r["city"],r["cuisine"],r.get("description"),r["lat"],r["lng"],r.get("rating"),r.get("open_hours"),r["is_open"],r.get("price_band")) for r in rs])
            cur.executemany("""INSERT INTO dishes(id,restaurant_id,name,veg_type,jain_friendly,spice_level,allergens,price,prep_minutes,rating) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET restaurant_id=excluded.restaurant_id,name=excluded.name,veg_type=excluded.veg_type,jain_friendly=excluded.jain_friendly,spice_level=excluded.spice_level,allergens=excluded.allergens,price=excluded.price,prep_minutes=excluded.prep_minutes,rating=excluded.rating""", [(d["id"],d["restaurant_id"],d["name"],d["veg_type"],d["jain_friendly"],d["spice_level"],[a.strip().lower() for a in d["allergens"]],d["price"],d["prep_minutes"],d.get("rating")) for d in ds])
            cur.execute("SELECT (SELECT count(*) FROM restaurants),(SELECT count(*) FROM dishes),(SELECT count(*) FROM dishes d LEFT JOIN restaurants r ON r.id=d.restaurant_id WHERE r.id IS NULL)")
            counts = cur.fetchone()
            if counts != (120,3000,0): raise RuntimeError(f"Expected (120,3000,0), database reports {counts}")
            cur.execute("SELECT id,name,city,cuisine,description,lat,lng,rating,open_hours,is_open,price_band FROM restaurants ORDER BY id")
            got_restaurants=cur.fetchall()
            expected_restaurants=[(r["id"],r["name"],r["city"],r["cuisine"],r.get("description"),r["lat"],r["lng"],Decimal(str(r["rating"])) if r.get("rating") is not None else None,r.get("open_hours"),r["is_open"],r.get("price_band")) for r in sorted(rs,key=lambda x:x["id"])]
            if got_restaurants != expected_restaurants:
                mismatch=next(i for i,(actual,want) in enumerate(zip(got_restaurants,expected_restaurants)) if actual!=want)
                raise RuntimeError(f"Imported restaurant row differs from source: {expected_restaurants[mismatch][0]} actual={got_restaurants[mismatch]!r} expected={expected_restaurants[mismatch]!r}")
            cur.execute("SELECT id,restaurant_id,name,veg_type,jain_friendly,spice_level,allergens,price,prep_minutes,rating FROM dishes ORDER BY id")
            got_dishes=cur.fetchall()
            expected_dishes=[(d["id"],d["restaurant_id"],d["name"],d["veg_type"],d["jain_friendly"],d["spice_level"],[a.strip().lower() for a in d["allergens"]],Decimal(str(d["price"])),d["prep_minutes"],Decimal(str(d["rating"])) if d.get("rating") is not None else None) for d in sorted(ds,key=lambda x:x["id"])]
            if got_dishes != expected_dishes: raise RuntimeError("Imported dish rows differ from source JSON")
    print(f"Seed verified: {counts[0]} restaurants, {counts[1]} dishes, {counts[2]} orphan dishes.")

if __name__ == "__main__": main()

"""Pure logic: CSV checks, pandas filters, AI-plan validation, text export."""
import json, re
from datetime import timedelta
from pathlib import Path
import pandas as pd

COLS = ["place_id","city","attraction","type","entry_fee","visit_hours","open_days"]
WEEK = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
MAX_HOURS = 8

def parse_days(text):
    t = str(text).strip().replace("–","-").replace("—","-")
    if t.lower() in ("daily","all days"): return set(WEEK)
    out = set()
    for part in t.split(","):
        ends = [p.strip()[:3].title() for p in part.split("-")]
        if len(ends) > 2 or any(e not in WEEK for e in ends): raise ValueError(f"Bad open_days: {text}")
        a, b = WEEK.index(ends[0]), WEEK.index(ends[-1])
        out |= {WEEK[(a+i) % 7] for i in range((b-a) % 7 + 1)}
    return out

def check_data(df):
    missing = [c for c in COLS if c not in df.columns]
    if missing: raise ValueError("Missing columns: " + ", ".join(missing))
    if df.empty: raise ValueError("The file has no rows.")
    df = df[COLS].copy()
    if df.isna().any().any(): raise ValueError("The file has blank cells.")
    for c in ("entry_fee","visit_hours"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
        if df[c].isna().any() or (df[c] < 0).any(): raise ValueError(f"{c} must be a number, 0 or more.")
    df["place_id"] = df["place_id"].astype(str)
    if df["place_id"].duplicated().any(): raise ValueError("place_id values must be unique.")
    df["open_days"].apply(parse_days)
    return df

def filter_places(df, city, interests, budget):
    m = (df["city"].str.lower() == city.strip().lower()) & (df["entry_fee"] <= budget) & (df["visit_hours"] <= MAX_HOURS)
    if interests: m &= df["type"].isin(interests)
    return df[m]

def weekdays(start, n):
    return [WEEK[(start + timedelta(i)).weekday()] for i in range(n)]

def build_payload(places, days, budget):
    rows = [{"id": r.place_id, "name": r.attraction, "type": r.type, "hours": float(r.visit_hours),
             "fee": float(r.entry_fee),
             "allowed_days": [i+1 for i, d in enumerate(days) if d in parse_days(r.open_days)]}
            for r in places.head(40).itertuples()]
    return json.dumps({"number_of_days": len(days), "max_hours_per_day": MAX_HOURS,
                       "total_fee_budget": budget, "places": rows})

def parse_plan(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m: raise ValueError("No JSON found")
    return json.loads(m.group())

def validate(plan, places, days, budget):
    """Return a list of problems. An empty list means the plan is accepted."""
    try:
        items = [(int(d["day"]), [str(p) for p in d["places"]], str(d["notes"])) for d in plan["days"]]
    except (KeyError, TypeError, ValueError):
        return ["JSON must be {days:[{day,places,notes}]}"]
    if [i[0] for i in items] != list(range(1, len(days)+1)):
        return [f"Return days 1 to {len(days)} in order"]
    info, used, errors = places.set_index("place_id"), [], []
    for n, ids, _ in items:
        unknown = [p for p in ids if p not in info.index]
        if unknown: errors.append(f"Day {n}: ids not in dataset {unknown}"); continue
        hours = info.loc[ids, "visit_hours"].sum()
        if hours > MAX_HOURS: errors.append(f"Day {n}: {hours} hours exceeds {MAX_HOURS}")
        for p in ids:
            if days[n-1] not in parse_days(info.at[p, "open_days"]):
                errors.append(f"Day {n}: {p} is closed on {days[n-1]}")
        used += ids
    if errors: return errors
    if len(used) != len(set(used)): errors.append("A place is repeated")
    spent = info.loc[used, "entry_fee"].sum()
    if spent > budget: errors.append(f"Fees {spent} exceed budget {budget}")
    if not used: errors.append("The plan has no places")
    for n, ids, _ in items:
        if not ids and any(p not in used and days[n-1] in parse_days(r.open_days) and spent + r.entry_fee <= budget
                           for p, r in info.iterrows()):
            errors.append(f"Day {n} is empty although a place fits")
    return errors

def make_plan(ask, system, places, days, budget, tries=3):
    """ask(system, user) -> str. Rejects and regenerates invalid plans."""
    payload = build_payload(places, days, budget)
    user, errors = payload, []
    for attempt in range(1, tries+1):
        try:
            plan = parse_plan(ask(system, user))
            errors = validate(plan, places, days, budget)
        except ValueError as e:
            errors = [f"Invalid JSON: {e}"]
        if not errors: return plan, attempt
        user = payload + "\nYour last plan was rejected. Fix: " + "; ".join(errors)
    raise ValueError("No valid plan after %d tries: %s" % (tries, "; ".join(errors)))

def day_table(day, places):
    return places.set_index("place_id").loc[[str(p) for p in day["places"]]].reset_index()

def to_text(city, plan, places, dates, summary):
    out, total = [f"TRIP TO {city.upper()}", summary, ""], 0
    for d, date in zip(plan["days"], dates):
        t = day_table(d, places); cost = t["entry_fee"].sum(); total += cost
        out.append(f"Day {d['day']} ({date:%a %d %b %Y})")
        out += [f"  - {r.attraction}: {r.visit_hours} h, Rs {r.entry_fee:.0f}" for r in t.itertuples()]
        out += [f"  Tips: {d['notes']}", f"  Entry cost: Rs {cost:.0f} | Visit hours: {t['visit_hours'].sum():g}", ""]
    out += [f"Total entry cost per person: Rs {total:.0f}",
            "Verify timings, closing days and fees before you travel."]
    return "\n".join(out)

def prompt(name):
    return (Path(__file__).parent / "prompts" / name).read_text()

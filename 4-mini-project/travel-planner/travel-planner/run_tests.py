"""python run_tests.py         -> offline logic tests, writes test-log.md
python run_tests.py --live  -> 10 real Groq inputs, prompt v1 vs v2, writes live-test-log.md"""
import json, os, sys
from datetime import date
import pandas as pd
import planner as P

df = P.check_data(pd.read_csv("data/attractions.csv"))
MON = date(2027, 1, 4)

def offline():
    chn = P.filter_places(df, "Chennai", [], 1000)
    def v(days, budget=1000, start=0):
        week = P.WEEK[start:start+len(days)]
        return P.validate({"days":[{"day":i+1,"places":d,"notes":""} for i,d in enumerate(days)]}, chn, week, budget)
    def bad_file(frame):
        try: P.check_data(frame)
        except ValueError: return True
        return False
    def regen():
        replies = iter(["not json", json.dumps({"days":[{"day":1,"places":["P001"],"notes":"ok"}]})])
        return P.make_plan(lambda s,u: next(replies), "", chn, ["Mon"], 1000)[1] == 2
    cases = [
        ("Valid one-day plan accepted", not v([["P001","P002"]])),
        ("More than 8 hours rejected", bool(v([["P006","P003","P005"]]))),
        ("Closed attraction rejected (museum on Friday)", bool(v([["P003"]], start=4))),
        ("Unknown place rejected", bool(v([["P999"]]))),
        ("Repeated place rejected", bool(v([["P001"],["P001"]]))),
        ("Over-budget plan rejected", bool(v([["P006"]], budget=100))),
        ("City with no attractions gives empty result", P.filter_places(df,"Atlantis",[],1000).empty),
        ("1-day, many interests keeps only Chennai matches", set(P.filter_places(df,"chennai",["Beach","Museum","Park","Temple","Heritage"],500).city)=={"Chennai"}),
        ("Zero budget keeps only free places", P.filter_places(df,"Chennai",[],0).entry_fee.eq(0).all()),
        ("Empty file rejected", bad_file(df.iloc[0:0])),
        ("Missing column rejected", bad_file(df.drop(columns="entry_fee"))),
        ("Invalid AI output is regenerated", regen()),
    ]
    rows = [f"| {i} | {n} | {'Pass' if ok else 'FAIL'} |" for i,(n,ok) in enumerate(cases,1)]
    open("test-log.md","w").write("# Offline logic tests (no API calls)\n\n| # | Test | Result |\n|---|---|---|\n"+"\n".join(rows)+"\n")
    print("\n".join(rows))

def live():
    from llm import make_ask, MODEL
    ask = make_ask(os.environ["GROQ_API_KEY"])
    inputs = [("Chennai",1,2000,["Beach","Museum","Park","Temple","Heritage"]),("Atlantis",2,500,[]),
              ("Chennai",3,1000,[]),("Madurai",2,100,["Temple"]),("Ooty",2,300,[]),("Mysuru",3,500,[]),
              ("Kochi",2,400,["Museum","Beach"]),("Jaipur",2,600,["Heritage"]),("Puducherry",1,0,["Beach"]),
              ("Hyderabad",4,800,[])]
    out = [f"# Live tests, model {MODEL}, start {MON}", "", "| City | Days | Budget | v1 | v2 |", "|---|---|---|---|---|"]
    for city,n,budget,interests in inputs:
        places, res = P.filter_places(df, city, interests, budget), []
        for name in ("plan_v1.txt","plan_v2.txt"):
            if places.empty: res.append("Pass (no match, no API call)"); continue
            try: res.append(f"Pass (try {P.make_plan(ask,P.prompt(name),places,P.weekdays(MON,n),budget)[1]})")
            except Exception as e: res.append(f"FAIL: {str(e)[:80]}")
        out.append(f"| {city} | {n} | {budget} | {res[0]} | {res[1]} |"); print(out[-1])
    open("live-test-log.md","w").write("\n".join(out)+"\n")

if __name__ == "__main__":
    live() if "--live" in sys.argv else offline()

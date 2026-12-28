# -*- coding: utf-8 -*-
"""10k (12/5 규칙 보강 후) 진출 전용 접근로 목록(10_M1_10)을 새 접근로로 다시 만듦 — 10_M1_수집.py flow()와 같은 규칙:
갈래 방위 ±45° 안의 OSM 구간이 모두 '나가는' 일방통행이면 진출 전용(12/3 연구 지시: 진입 차로가 없어 제외). 이전 목록은 보관_규칙보강전_1205"""
import csv, json
from pathlib import Path
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def adiff(a, b): v = abs(a - b) % 360; return min(v, 360 - v)
BR = {r["osm_id"]: r["brgs"] for r in rc(V2 / "02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_tol10_th45.csv")}
def flow(l):
    ent = [(float(t[:-1]), t[-1]) for t in BR.get(str(l["osm_id"]), "").split(";") if t]
    near_ = {f for a, f in ent if adiff(a, l["leg_bearing"]) <= 45}
    if not near_ or "t" in near_ or near_ == {"i", "o"}: return "양방향"
    return "진출 전용" if near_ == {"o"} else "진입 전용"
legs = [dict(l, osm_id=i["osm_id"]) for i in json.load(open(M1 / "10_M1_01_접근로.json", encoding="utf-8"))["items"] for l in i["legs"]]
out = [l for l in legs if flow(l) == "진출 전용"]
old = {r["leg_id"] for r in rc(M1 / "보관_규칙보강전_1205/10_M1_10_진출전용_접근로.csv")}
new = {l["leg_id"] for l in out}
print("접근로", len(legs), "진출 전용", len(out), "| 이전 목록과 같음", len(new & old), "새로", len(new - old), "빠짐", len(old - new))
with open(M1 / "10_M1_10_진출전용_접근로.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["leg_id", "osm_id"]); [w.writerow([l["leg_id"], l["osm_id"]]) for l in out]

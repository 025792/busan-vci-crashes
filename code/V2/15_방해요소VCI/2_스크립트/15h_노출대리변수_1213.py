# -*- coding: utf-8 -*-
"""15h 심사 B-4: 노출 대리변수를 V2 교차로에 붙여 음이항 통제변수로 넣어 봄
대리변수 = 교차로 중심 300m 안 버스정류장·POI(상점·편의시설)·지하철 출입구/역 수 (V1/007_노출변수/결과/01_*.csv, OSM 원점 좌표)
  · 2018 판(01_*_2018.csv)도 같이 계산 — 영상 시점(2017~2018)에 가까움
모형 = 15b와 같은 접근로 표·NB2·교차로 군집 SE, 지표 1SD. 통제 = 편도 2+·50 이상 + ln(1+개수) 3개
출력: 3_결과/15h_노출통제_결과.csv"""
import json, math, sys
from pathlib import Path
import numpy as np, pandas as pd, statsmodels.api as sm
V2 = Path(__file__).resolve().parents[2]; M1 = V2/"10_방법1/3_결과"; OUT = V2/"15_방해요소VCI/3_결과"; X7 = V2.parent/"V1/007_노출변수/결과"
I = [(str(it["osm_id"]), it["lat"], it["lon"]) for it in json.load(open(M1/"10_M1_01_접근로.json", encoding="utf-8"))["items"]]
R = 6371008.8
def counts(f, rad=300):
    P = pd.read_csv(X7/f); la = np.radians(P.lat.values); lo = np.radians(P.lon.values); out = {}
    for o, a, b in I:
        a_, b_ = math.radians(a), math.radians(b)
        d = 2*R*np.arcsin(np.sqrt(np.sin((la-a_)/2)**2 + math.cos(a_)*np.cos(la)*np.sin((lo-b_)/2)**2)); out[o] = int((d <= rad).sum())
    return out
src = open(V2/"15_방해요소VCI/2_스크립트/15b_대안지표_재분석_1213.py", encoding="utf-8").read().split("VARS = sys.argv")[0]
g = {"__file__": str(V2/"15_방해요소VCI/2_스크립트/15b_대안지표_재분석_1213.py")}; sys_argv = sys.argv; exec(src, g)
IMG, A7, Z7, cnt, LEGS, M2 = g["IMG"], g["A7"], g["Z7"], g["cnt"], g["LEGS"], g["M2"]
res = []
for ver, suf in (("현재", ""), ("2018", "_2018")):
    C = {k: counts(f"01_{k}{suf}.csv") for k in ("bus_stop", "poi", "subway")}
    for v in ("VCI", "D6_share"):
        s = IMG[v]; va = {}; 
        for r in A7:
            if r["상태"] == "완료": va.setdefault(r["leg_id"], []).append(float(s[r["image"]]))
        vz = {r["leg_id"]: float(s[r["image"]]) for r in Z7}; rows = []
        for k, o in LEGS:
            n = cnt.get(k, 0); m2 = M2.get(k)
            if not m2: continue
            if n and va.get(k): x = np.mean(va[k])
            elif not n and k in vz: x = vz[k]
            else: continue
            rows.append(dict(osm=o, y=n, v=x, l2=int(float(m2["LANES"]) >= 2), s50=int(float(m2["MAX_SPD"]) >= 50), **{f"ln_{c}": math.log1p(C[c][o]) for c in C}))
        D = pd.DataFrame(rows)
        for nm, ctrl in (("차로·속도", ["l2", "s50"]), ("차로·속도+노출 대리", ["l2", "s50", "ln_bus_stop", "ln_poi", "ln_subway"])):
            X = pd.DataFrame({"z": (D.v-D.v.mean())/D.v.std()}); 
            for c in ctrl: X[c] = D[c]
            m = sm.NegativeBinomial(D.y.values, sm.add_constant(X).values).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": pd.factorize(D.osm)[0]})
            row = dict(대리변수판=ver, 지표=v, 통제=nm, 접근로=len(D), IRR=round(math.exp(m.params[1]), 6), CI=f"{math.exp(m.params[1]-1.96*m.bse[1]):.3f}~{math.exp(m.params[1]+1.96*m.bse[1]):.3f}", p=m.pvalues[1])
            for i, c in enumerate(ctrl): row[f"IRR_{c}"] = round(math.exp(m.params[2+i]), 3); row[f"p_{c}"] = round(m.pvalues[2+i], 4)
            res.append(row); print(row, flush=True)
import os; pd.DataFrame(res).to_csv(OUT/("15h_노출통제_결과" + ("_" + os.environ["ATYPE"] if os.environ.get("ATYPE") else "") + ".csv"), index=False, encoding="utf-8-sig")

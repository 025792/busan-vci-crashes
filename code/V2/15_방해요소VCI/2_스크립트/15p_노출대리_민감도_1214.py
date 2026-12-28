# -*- coding: utf-8 -*-
"""15p 심사 B-4 보완: 노출 대리 변수의 반경·변환 민감도(방법 3, VCI, 2018 OSM)
반경: 76m(250ft, Yue 2024 A-10의 교차로 주변 POI·정류장 기준), 300m(원래), 402m(0.25마일, Yue 2024의 인구 버퍼)
변환: ln(1+개수)(원래) / 개수 그대로(Stiles et al., 2022 B-10처럼 개수로 투입)
출력: 3_결과/15p_노출대리_민감도.csv"""
import math, sys
from pathlib import Path
import numpy as np, pandas as pd, statsmodels.api as sm
HERE = Path(__file__).resolve().parent; V2 = HERE.parents[1]; OUT = V2/"15_방해요소VCI/3_결과"
s = open(HERE/"15h_노출대리변수_1213.py", encoding="utf-8").read().split("res = []")[0]
g = {"__file__": str(HERE/"15h_노출대리변수_1213.py")}; exec(compile(s, "15h", "exec"), g)
counts, IMG, A7, Z7, cnt, LEGS, M2 = g["counts"], g["IMG"], g["A7"], g["Z7"], g["cnt"], g["LEGS"], g["M2"]
sv = IMG["VCI"]; va = {}
for r in A7:
    if r["상태"] == "완료": va.setdefault(r["leg_id"], []).append(float(sv[r["image"]]))
vz = {r["leg_id"]: float(sv[r["image"]]) for r in Z7}
res = []
for rad in (76, 300, 402):
    C = {k: counts(f"01_{k}_2018.csv", rad) for k in ("bus_stop", "poi", "subway")}
    for tr in ("ln(1+개수)", "개수"):
        rows = []
        for k, o in LEGS:
            n = cnt.get(k, 0); m2 = M2.get(k)
            if not m2: continue
            if n and va.get(k): x = np.mean(va[k])
            elif not n and k in vz: x = vz[k]
            else: continue
            f = (lambda c: math.log1p(c)) if tr.startswith("ln") else (lambda c: float(c))
            rows.append(dict(osm=o, y=n, v=x, l2=int(float(m2["LANES"]) >= 2), s50=int(float(m2["MAX_SPD"]) >= 50), **{c: f(C[c][o]) for c in C}))
        D = pd.DataFrame(rows); X = pd.DataFrame({"z": (D.v-D.v.mean())/D.v.std()})
        for c in ["l2", "s50", "bus_stop", "poi", "subway"]: X[c] = D[c]
        m = sm.NegativeBinomial(D.y.values, sm.add_constant(X).values).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": pd.factorize(D.osm)[0]})
        row = dict(반경m=rad, 변환=tr, 접근로=len(D), VCI_IRR=round(math.exp(m.params[1]), 4), VCI_p=m.pvalues[1])
        for i, c in enumerate(["l2", "s50", "bus_stop", "poi", "subway"]): row[c+"_IRR"] = round(math.exp(m.params[2+i]), 4); row[c+"_p"] = round(m.pvalues[2+i], 4)
        res.append(row); print(row, flush=True)
pd.DataFrame(res).to_csv(OUT/"15p_노출대리_민감도.csv", index=False, encoding="utf-8-sig")

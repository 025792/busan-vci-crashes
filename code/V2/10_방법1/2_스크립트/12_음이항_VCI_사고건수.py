# -*- coding: utf-8 -*-
"""12 음이항 회귀: 접근로 VCI와 사고 건수 (12/2 연구 결정 '음이항 회귀')
단위 = 접근로. y = 10년(2016~2025) 주간 사고 건수, x = 접근로 평균 VCI(연구 결정: 접근로에 VCI가 여러 개면 평균)
  · 사고 있는 접근로 = 그 접근로 사고들의 사진 VCI 평균, 사고 없는 접근로 = 교차로 중심 기준 사진 VCI (상태 '완료'만)
모형 = 음이항(NB2) 회귀(Lord & Mannering, D-6), 표준오차 = 교차로 군집(Abadie et al., 2017, D-9)
통제: 방법 1 = OSM 도로 등급(간선·보조간선·집산·국지) / 방법 2 = 편도 2차로 이상, 제한속도 50 이상
VCI는 표준화(평균 0, 표준편차 1) → IRR = VCI가 1 표준편차 높을 때 사고 건수 배수
출력: 3_결과/12_음이항_결과.csv  (venv python3 로 실행)"""
import csv, json
from pathlib import Path
from collections import defaultdict
import numpy as np, pandas as pd
import statsmodels.api as sm
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"
D = json.load(open(M1 / "10_M1_01_접근로.json", encoding="utf-8"))["items"]
G = {"motorway": "간선", "trunk": "간선", "primary": "간선", "secondary": "보조간선", "tertiary": "집산"}
legs = {l["leg_id"]: dict(osm=str(I["osm_id"]), 등급=G.get((l.get("highway") or "").replace("_link", ""), "국지")) for I in D for l in I["legs"]}
cnt = defaultdict(int)
for r in csv.DictReader(open(M1 / "10_M1_04_사고배정.csv", encoding="utf-8-sig")): cnt[r["leg_id"]] += 1
import sys
INCL = "--검수전" in sys.argv   # 12/2 밤: 검수 제외 사진도 포함한 결과(연구 결정: 제외 포함·미포함 비교)
OKS = lambda st: st == "완료" or (INCL and st.startswith("검수 제외"))
va = defaultdict(list)
for r in csv.DictReader(open(M1 / "10_M1_07_사고별_VCI.csv", encoding="utf-8-sig")):
    if OKS(r["상태"]): va[r["leg_id"]].append(float(r["VCI_static11"]))
vz = {r["leg_id"]: float(r["VCI_static11"]) for r in csv.DictReader(open(M1 / "10_M1_07_사고없는접근로_VCI.csv", encoding="utf-8-sig")) if OKS(r["상태"])}
rows = []
for k, L in legs.items():
    n = cnt.get(k, 0); v = np.mean(va[k]) if n and va.get(k) else (vz.get(k) if not n else None)
    if v is None: continue
    rows.append(dict(leg_id=k, osm=L["osm"], 등급=L["등급"], y=n, vci=v))
df = pd.DataFrame(rows)
M2 = {l["leg_id"]: l for I in json.load(open(V2 / "11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
def fit(d, ctrl, name):
    d = d.copy(); d["z"] = (d.vci - d.vci.mean()) / d.vci.std()
    X = pd.DataFrame({"VCI(1SD)": d.z})
    for c in ctrl: X[c] = d[c].astype(float)
    X = sm.add_constant(X)
    m = sm.NegativeBinomial(d.y.values, X.values).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.osm)[0]})
    b, se = m.params[1], m.bse[1]
    out = dict(분석=name, 접근로=len(d), 사고_합=int(d.y.sum()), 사고0건_접근로=int((d.y == 0).sum()), 교차로=d.osm.nunique(), VCI_SD=round(d.vci.std(), 3),
               IRR=round(np.exp(b), 3), CI=f"{np.exp(b - 1.96 * se):.3f}~{np.exp(b + 1.96 * se):.3f}", p=m.pvalues[1], alpha=round(float(m.params[-1]), 3))
    for i, c in enumerate(ctrl): out[f"IRR_{c}"] = round(float(np.exp(m.params[2 + i])), 3)
    return out
res = []
for g in ("보조간선", "집산", "국지"): df[f"등급_{g}"] = (df.등급 == g).astype(int)   # 기준 = 간선
C1 = ["등급_보조간선", "등급_집산", "등급_국지"]
res.append(fit(df, [], "방법 1 · 통제 없음"))
res.append(fit(df, C1, "방법 1 · 도로 등급 통제"))
for g in ("간선", "보조간선", "집산", "국지"): res.append(fit(df[df.등급 == g], [], f"방법 1 · {g}만"))
d2 = df[df.leg_id.isin(M2)].copy()
d2["편도2+"] = [int(float(M2[k]["LANES"]) >= 2) for k in d2.leg_id]; d2["50이상"] = [int(float(M2[k]["MAX_SPD"]) >= 50) for k in d2.leg_id]
res.append(fit(d2, [], "방법 2 · 통제 없음"))
res.append(fit(d2, ["편도2+", "50이상"], "방법 2 · 차로·속도 통제"))
sub = []
for a, b_ in ((0, 0), (0, 1), (1, 0), (1, 1)):
    t = f"방법 2 · {'편도 2+' if a else '편도 1'}, {'50 이상' if b_ else '50 미만'}"
    sub.append(fit(d2[(d2["편도2+"] == a) & (d2["50이상"] == b_)], [], t))
o = sorted(range(4), key=lambda i: sub[i]["p"]); run = 0
for j, i in enumerate(o): run = max(run, min(1.0, (4 - j) * sub[i]["p"])); sub[i]["p_Holm(4유형)"] = run
res += sub
for r in res: r["p"] = f"{r['p']:.3g}"; r["p_Holm(4유형)"] = f"{r['p_Holm(4유형)']:.3g}" if "p_Holm(4유형)" in r else ""
keys = list(dict.fromkeys(k for r in res for k in r))
with open(M1 / ("12_음이항_결과" + ("_검수전" if INCL else "") + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(res)
for r in res: print(r)
print("등급별 접근로:", df.등급.value_counts().to_dict(), "| 사고 있는 비율:", df.groupby("등급").y.apply(lambda s: round((s > 0).mean(), 3)).to_dict())

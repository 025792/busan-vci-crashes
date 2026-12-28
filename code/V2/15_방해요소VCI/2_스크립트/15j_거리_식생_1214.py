# -*- coding: utf-8 -*-
"""15j 12/14 추가 분석 (방법 3, 음이항 NB2, 교차로 군집 SE, 지표 1SD)
(1) 촬영 거리(기준점→영상 촬영 지점, 10_M1_07의 기준에서_m): 접근로 값 = VCI와 같은 방식(사고 영상 평균 / 교차로 중심 영상 1장)
    a. ln(1+거리)를 통제변수로 추가  b. 거리 20m 초과 영상 제외(본 연구의 설정, 민감도)
(2) 식생 비율(정적 11클래스 중 vegetation) 분리: VCI·식생을 함께 넣은 모형, 식생만 넣은 모형
출력: 3_결과/15j_거리_식생.csv"""
import csv, json, collections, math
from pathlib import Path
import numpy as np, pandas as pd, statsmodels.api as sm
V2 = Path(__file__).resolve().parents[2]; M1 = V2/"10_방법1/3_결과"; OUT = V2/"15_방해요소VCI/3_결과"
rc = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
IMG = pd.read_csv(OUT/"15a_영상별_지표.csv").set_index("image")
A7 = rc(M1/"10_M1_07_사고별_VCI.csv"); Z7 = [r for r in rc(M1/"10_M1_07_사고없는접근로_VCI.csv") if r["상태"] == "완료"]
ASG = rc(M1/"10_M1_04_사고배정.csv"); cnt = collections.Counter(r["leg_id"] for r in ASG)
M2 = {l["leg_id"]: l for I in json.load(open(V2/"11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
LEGS = [(l["leg_id"], str(I["osm_id"])) for I in json.load(open(M1/"10_M1_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"]]
def table(maxd=None):
    va = collections.defaultdict(list)
    for r in A7:
        if r["상태"] == "완료" and (maxd is None or float(r["기준에서_m"]) <= maxd): va[r["leg_id"]].append((r["image"], float(r["기준에서_m"])))
    vz = {r["leg_id"]: (r["image"], float(r["기준에서_m"])) for r in Z7 if maxd is None or float(r["기준에서_m"]) <= maxd}
    rows = []
    for k, o in LEGS:
        m2 = M2.get(k)
        if not m2: continue
        n = cnt.get(k, 0)
        if n and va.get(k): L = va[k]
        elif not n and k in vz: L = [vz[k]]
        else: continue
        ims = [a for a, _ in L]
        rows.append(dict(leg=k, osm=o, y=n, VCI=IMG.loc[ims, "VCI"].mean(), veg=IMG.loc[ims, "p_vegetation"].mean(), dist=np.mean([b for _, b in L]),
                         l2=int(float(m2["LANES"]) >= 2), s50=int(float(m2["MAX_SPD"]) >= 50)))
    d = pd.DataFrame(rows); d["lndist"] = np.log1p(d.dist); return d
def nb(d, zs, ctrl):
    X = pd.DataFrame({z: (d[z]-d[z].mean())/d[z].std() for z in zs})
    for c in ctrl: X[c] = d[c].astype(float)
    m = sm.NegativeBinomial(d.y.values, sm.add_constant(X).values).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.osm)[0]})
    return [(z, math.exp(m.params[i+1]), math.exp(m.params[i+1]-1.96*m.bse[i+1]), math.exp(m.params[i+1]+1.96*m.bse[i+1]), m.pvalues[i+1]) for i, z in enumerate(zs)]
res = []
def add(an, tgt, d, zs, ctrl):
    for z, irr, lo, hi, p in nb(d, zs, ctrl): res.append(dict(분석=an, 대상=tgt, 접근로=len(d), 변수=z, IRR=round(irr, 4), CI하=round(lo, 4), CI상=round(hi, 4), p=round(p, 4)))
D = table(); B = D[(D.l2 == 1) & (D.s50 == 1)]
res.append(dict(분석="기술", 대상="전체", 접근로=len(D), 변수="거리 중앙값(사고 발생/미발생)", IRR=round(D[D.y > 0].dist.median(), 1), CI하=round(D[D.y == 0].dist.median(), 1), CI상=round(D.VCI.corr(D.lndist, method="spearman"), 3), p=round(D.VCI.corr(D.veg, method="spearman"), 3)))
add("원래(재현)", "전체", D, ["VCI"], ["l2", "s50"]); add("원래(재현)", "편도 2+·50 이상", B, ["VCI"], [])
add("거리 통제", "전체", D, ["VCI"], ["l2", "s50", "lndist"]); add("거리 통제", "편도 2+·50 이상", B, ["VCI"], ["lndist"])
D20 = table(20); B20 = D20[(D20.l2 == 1) & (D20.s50 == 1)]
add("거리 20m 초과 영상 제외", "전체", D20, ["VCI"], ["l2", "s50"]); add("거리 20m 초과 영상 제외", "편도 2+·50 이상", B20, ["VCI"], [])
add("식생만", "전체", D, ["veg"], ["l2", "s50"]); add("식생만", "편도 2+·50 이상", B, ["veg"], [])
add("VCI+식생", "전체", D, ["VCI", "veg"], ["l2", "s50"]); add("VCI+식생", "편도 2+·50 이상", B, ["VCI", "veg"], [])
add("VCI+식생+거리", "전체", D, ["VCI", "veg"], ["l2", "s50", "lndist"]); add("VCI+식생+거리", "편도 2+·50 이상", B, ["VCI", "veg"], ["lndist"])
pd.DataFrame(res).to_csv(OUT/"15j_거리_식생.csv", index=False, encoding="utf-8-sig"); print(pd.DataFrame(res).to_string())

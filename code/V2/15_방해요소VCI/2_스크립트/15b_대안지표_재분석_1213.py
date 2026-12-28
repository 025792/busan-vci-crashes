# -*- coding: utf-8 -*-
"""15b 대안 지표로 방법 1·2·3 핵심 분석 반복 (기존 스크립트와 같은 식)
접근로 표 = 12b와 같음(사고 접근로 = 사고 지점 사진 지표 평균, 미발생 = 교차로 중심 사진 1장)
상관 = 16_상관분석_1204의 clus(교차로 군집 SE)·rank, 음이항 = 12_음이항(NB2, 군집 SE, 지표 1SD), 평균 차 = 10f cl_t
연령대 = 16i, 방법 3 = 표준링크 접근로(12b 방법2_대상)
출력: 3_결과/15b_대안지표_결과.csv"""
import csv, json, collections, sys, math, os
from pathlib import Path
import numpy as np, pandas as pd, statsmodels.api as sm
V2 = Path(__file__).resolve().parents[2]; M1 = V2/"10_방법1/3_결과"; OUT = V2/"15_방해요소VCI/3_결과"
g_ = {"__file__": str(V2/"10_방법1/2_스크립트/16_상관분석_1204.py")}
exec(open(V2/"10_방법1/2_스크립트/16_상관분석_1204.py", encoding="utf-8").read().split("R = [r for")[0], g_); clus, rank = g_["clus"], g_["rank"]
rc = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
IMG = pd.read_csv(OUT/"15a_영상별_지표.csv").set_index("image")
A7 = [r for r in rc(M1/"10_M1_07_사고별_VCI.csv")]; Z7 = [r for r in rc(M1/"10_M1_07_사고없는접근로_VCI.csv") if r["상태"] == "완료"]
EXCL = set(open(os.environ["EXCL"], encoding="utf-8").read().split()) if os.environ.get("EXCL") else set()   # 15d: 민감도용 제외 영상
for r in A7:
    if r["image"] in EXCL: r["상태"] = "민감도 제외"
Z7 = [r for r in Z7 if r["image"] not in EXCL]
ASG = rc(M1/"10_M1_04_사고배정.csv")
YR = tuple(map(int, os.environ["YEARS"].split("-"))) if os.environ.get("YEARS") else None   # 15e: 사고 연도 제한 민감도(B-5)
if YR:
    ASG = [r for r in ASG if YR[0] <= int(r["acdnt_year"]) <= YR[1]]; ok_ = {r["acdnt_no"] for r in ASG}
    for r in A7:
        if r["acdnt_no"] not in ok_: r["상태"] = "연도 제외"
AT = os.environ.get("ATYPE")   # 15g: 사고 유형 제한(C-1)
if AT:
    ASG = [r for r in ASG if r["acdnt_hdc"] == AT]; ok2 = {r["acdnt_no"] for r in ASG}
    for r in A7:
        if r["acdnt_no"] not in ok2: r["상태"] = "유형 제외"
cnt = collections.Counter(r["leg_id"] for r in ASG)
EP = collections.defaultdict(float)
for r in ASG: EP[r["leg_id"]] += float(r["EPDO_TAAS"] or 0)
M2 = {l["leg_id"]: l for I in json.load(open(V2/"11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
LEGS = [(l["leg_id"], str(I["osm_id"])) for I in json.load(open(M1/"10_M1_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"]]
AG = ["19세 이하", "20-29세", "30-39세", "40-49세", "50-59세", "60세 이상"]; MAP = {"60-64세": "60세 이상", "65세 이상": "60세 이상"}
AGE = {r["acdnt_no"]: (MAP.get(r["가해자연령"], r["가해자연령"]) if MAP.get(r["가해자연령"], r["가해자연령"]) in AG else None) for r in A7}
def cl_t(y, d, g):
    y = np.asarray(y, float); X = np.column_stack([np.ones(len(y)), d]); XtX = np.linalg.inv(X.T@X); b = XtX@X.T@y; u = y-X@b
    G = collections.defaultdict(lambda: np.zeros(2))
    for xi, ui, gi in zip(X, u, g): G[gi] += xi*ui
    M = sum(np.outer(s, s) for s in G.values()); n, k, ng = len(y), 2, len(G)
    V = XtX@M@XtX*ng/(ng-1)*(n-1)/(n-k); se = np.sqrt(V[1, 1]); t = b[1]/se
    from scipy import stats; return b[1], 2*stats.t.sf(abs(t), ng-1), b[1]-1.96*se, b[1]+1.96*se
def nb(d, ctrl):
    z = (d.v-d.v.mean())/d.v.std(); X = pd.DataFrame({"z": z})
    for c in ctrl: X[c] = d[c].astype(float)
    m = sm.NegativeBinomial(d.y.values, sm.add_constant(X).values).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.osm)[0]})
    return math.exp(m.params[1]), m.pvalues[1], math.exp(m.params[1]-1.96*m.bse[1]), math.exp(m.params[1]+1.96*m.bse[1])
VARS = sys.argv[1:] or ["VCI", "D6_H", "D6_share", "D4_H", "D4_share", "SIMP", "ALL19"]
res = []
def add(v, m, an, n, est, p, lo=None, hi=None, ng=None): res.append(dict(지표=v, 방법=m, 분석=an, n=n, 값=round(est, 6), p=p, CI하=None if lo is None else round(lo, 4), CI상=None if hi is None else round(hi, 4), 교차로=ng))
for v in VARS:
    s = IMG[v]
    va = collections.defaultdict(list); acc = []
    for r in A7:
        if r["상태"] == "완료": x = float(s[r["image"]]); va[r["leg_id"]].append(x); acc.append((r["leg_id"], r["osm_id"], x))
    vz = {r["leg_id"]: float(s[r["image"]]) for r in Z7}
    rows = []
    for k, o in LEGS:
        n = cnt.get(k, 0)
        if n and va.get(k): x = np.mean(va[k])
        elif not n and k in vz: x = vz[k]
        else: continue
        m2 = M2.get(k); rows.append(dict(leg=k, osm=o, y=n, v=x, m3=bool(m2), ln=int(float(m2["LANES"])) if m2 else 0, sp=int(float(m2["MAX_SPD"])) if m2 else 0))
    D = pd.DataFrame(rows); D["l2"] = (D.ln >= 2).astype(int); D["s50"] = (D.sp >= 50).astype(int)
    def block(d, mname, nbctrl, t_on=True):
        a = d[d.y > 0]; x = a.v.values; g = a.osm.tolist()
        for yn, y in (("상관 r·사고 건수", a.y.values.astype(float)), ("상관 r·EPDO 합", np.array([EP[k] for k in a.leg])), ("상관 r·1건당 EPDO", np.array([EP[k] for k in a.leg])/a.y.values)):
            b, se, _, p, ng = clus(x, y, g); add(v, mname, yn, len(a), b, p, b-1.96*se, b+1.96*se, ng)
            if yn == "상관 r·사고 건수": rs, _, _, ps, _ = clus(rank(x), rank(y), g); add(v, mname, "스피어만 ρ·사고 건수", len(a), rs, ps)
        irr, p, lo, hi = nb(d, []); add(v, mname, "음이항 IRR(통제 없음)", len(d), irr, p, lo, hi, d.osm.nunique())
        if nbctrl: irr, p, lo, hi = nb(d, nbctrl); add(v, mname, "음이항 IRR(차로·속도 통제)", len(d), irr, p, lo, hi, d.osm.nunique())
        if t_on:
            z = d[d.y == 0]; dd, p, lo, hi = cl_t(list(a.v)+list(z.v), [1]*len(a)+[0]*len(z), list(a.osm)+list(z.osm)); add(v, mname, "평균 차(접근로 기준)", len(d), dd, p, lo, hi)
            legs = set(d.leg); ac = [t for t in acc if t[0] in legs]
            dd, p, lo, hi = cl_t([t[2] for t in ac]+list(z.v), [1]*len(ac)+[0]*len(z), [t[1] for t in ac]+list(z.osm)); add(v, mname, "평균 차(사고 기준)", len(ac)+len(z), dd, p, lo, hi)
    block(D, "방법 1", [])
    D3 = D[D.m3]; block(D3, "방법 3 전체", ["l2", "s50"])
    for l2 in (0, 1):
        for s5 in (0, 1):
            block(D3[(D3.l2 == l2) & (D3.s50 == s5)], f"방법 3 {'편도 2+' if l2 else '편도 1'}·{'50 이상' if s5 else '50 미만'}", [])
    # 방법 2 연령대(16i)
    L = D[D.y > 0].set_index("leg"); C = collections.defaultdict(collections.Counter)
    for r in ASG:
        if r["leg_id"] in L.index: C[r["leg_id"]][AGE.get(r["acdnt_no"])] += 1
    for a_ in AG:
        lg = [k for k in L.index if C[k][a_] > 0]
        b, se, _, p, ng = clus(L.loc[lg, "v"].values, np.array([C[k][a_] for k in lg], float), L.loc[lg, "osm"].tolist()); add(v, "방법 2", f"상관 r·사고 건수 {a_}", len(lg), b, p, b-1.96*se, b+1.96*se, ng)
    print(v, "done", flush=True)
pd.DataFrame(res).to_csv(OUT/("15b_대안지표_결과" + ("_" + "_".join(sys.argv[1:]) if sys.argv[1:] else "") + ("_" + Path(os.environ["EXCL"]).stem if EXCL else "") + (f"_사고{YR[0]}-{YR[1]}" if YR else "") + (f"_{AT}" if AT else "") + ".csv"), index=False, encoding="utf-8-sig")

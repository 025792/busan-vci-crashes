# -*- coding: utf-8 -*-
"""13 민감도: VCI 측정 위치 통일 (12/2 밤, 12 음이항 결과 '주의'의 후속)
주 분석(12): 사고 있는 접근로 = 사고 지점 사진 VCI 평균, 사고 없는 접근로 = 교차로 중심 기준 사진 VCI → 측정 위치가 집단마다 다름
민감도(13): 모든 접근로를 교차로 중심 기준 사진 1장(사고 없는 접근로와 같은 선정 규칙: 진입 차로 상류, 대체 없음)으로 VCI를 잼
  · 선정: CENTER_ALL=1 M1_SEL=13_중심전체_선정.csv 10_M1_수집.py select
  · VCI: GSV_M1=1 M1_SEL=13_중심전체_선정.csv M1_PFX=13_중심_05 09c_세그멘테이션_VCI.py
  · 사진 판정: 육안 판정 > 기존 자동 판정(10_M1_자동판정.csv) > 없으면 같은 모형(10i-3과 같은 학습 자료·설정)으로 새로 판정
모형·통제·하위집단은 12와 같음(음이항 NB2, 교차로 군집 표준오차, VCI 표준화)
출력: 3_결과/13_측정위치_민감도_결과.csv, 13_중심전체_자동판정_추가.csv"""
import csv, json, sys
from pathlib import Path
from collections import defaultdict
import numpy as np, pandas as pd
import statsmodels.api as sm
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"; R9 = V2 / "09_GSV_신규교차로/3_결과"
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
ROWS = rc(M1 / "13_중심_05_행별_VCI.csv")
OUTL = {r["leg_id"] for r in rc(M1 / "10_M1_10_진출전용_접근로.csv")}   # 12/3: 진출 전용 접근로 제외
ROWS = [r for r in ROWS if r["leg_id"] not in OUTL]
# 사진 판정 (10g와 같은 순서: 자동 판정을 먼저 읽고 육안 판정이 덮어씀)
J = {}
for f in ["10_M1_자동판정.csv", "09_GSV_06_사진검수_판정.csv", "09_GSV_07_저VCI_재검수_노출이상삭제.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_10_추가_검수_판정.csv", "10_M1_검수_판정.csv"]:
    for d in (R9, M1):
        if (d / f).exists():
            for r in rc(d / f): J[r["image"]] = r.get("판정", "")
need = sorted({r["image"] for r in ROWS if r["VCI_static11"] and r["image"] not in J})
if need:   # 10i-3과 같은 학습 자료·모형·임계
    from sklearn.ensemble import HistGradientBoostingClassifier
    F = pd.read_csv(M1 / "10_M1_09_사진특징.csv", encoding="utf-8-sig"); L = {}
    for f in ("09_GSV_06_사진검수_판정.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_07_저VCI_재검수_노출이상삭제.csv"):
        for _, r in pd.read_csv(R9 / f, encoding="utf-8-sig").iterrows(): L[r["image"]] = r["판정"]
    F["lab"] = F.image.map(L); cols = [c for c in F.columns if c not in ("image", "lab")]
    D = F[F.lab.notna() & (F.lab != "방향 다름")]
    m = HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, class_weight="balanced", random_state=0).fit(D[cols].values, (D.lab != "적합").astype(int).values)
    U = F[F.image.isin(need)].copy(); miss = len(need) - len(U)
    U["확률"] = m.predict_proba(U[cols].values)[:, 1].round(4); U["판정"] = np.where(U["확률"] >= 0.5, "자동 제외", "적합")
    U[["image", "판정", "확률"]].to_csv(M1 / "13_중심전체_자동판정_추가.csv", index=False, encoding="utf-8-sig")
    J.update(dict(zip(U.image, U.판정)))
    print(f"새 자동 판정 {len(U):,}장 {U['판정'].value_counts().to_dict()} · 특징 없음 {miss}장(분석에서 뺌)", flush=True)
INCL = "--검수전" in sys.argv   # 제외 판정 사진도 포함
vz = {}
for r in ROWS:
    if not r["VCI_static11"]: continue
    j = J.get(r["image"])
    if j is None: continue
    if j == "적합" or INCL: vz[r["leg_id"]] = float(r["VCI_static11"])
D0 = json.load(open(M1 / "10_M1_01_접근로.json", encoding="utf-8"))["items"]
G = {"motorway": "간선", "trunk": "간선", "primary": "간선", "secondary": "보조간선", "tertiary": "집산"}
legs = {l["leg_id"]: dict(osm=str(I["osm_id"]), 등급=G.get((l.get("highway") or "").replace("_link", ""), "국지")) for I in D0 for l in I["legs"]}
cnt = defaultdict(int)
for r in rc(M1 / "10_M1_04_사고배정.csv"): cnt[r["leg_id"]] += 1
df = pd.DataFrame([dict(leg_id=k, osm=L_["osm"], 등급=L_["등급"], y=cnt.get(k, 0), vci=vz[k]) for k, L_ in legs.items() if k in vz])
M2 = {l["leg_id"]: l for I in json.load(open(V2 / "11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
def fit(d, ctrl, name):
    d = d.copy(); d["z"] = (d.vci - d.vci.mean()) / d.vci.std()
    X = pd.DataFrame({"VCI(1SD)": d.z})
    for c in ctrl: X[c] = d[c].astype(float)
    X = sm.add_constant(X)
    m_ = sm.NegativeBinomial(d.y.values, X.values).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.osm)[0]})
    b, se = m_.params[1], m_.bse[1]
    return dict(분석=name, 접근로=len(d), 사고_합=int(d.y.sum()), 사고0건_접근로=int((d.y == 0).sum()), 교차로=d.osm.nunique(), VCI_SD=round(d.vci.std(), 3),
                IRR=round(np.exp(b), 3), CI=f"{np.exp(b - 1.96 * se):.3f}~{np.exp(b + 1.96 * se):.3f}", p=m_.pvalues[1])
for g in ("보조간선", "집산", "국지"): df[f"등급_{g}"] = (df.등급 == g).astype(int)
res = [fit(df, [], "방법 1 · 통제 없음"), fit(df, ["등급_보조간선", "등급_집산", "등급_국지"], "방법 1 · 도로 등급 통제")]
for g in ("간선", "보조간선", "집산", "국지"): res.append(fit(df[df.등급 == g], [], f"방법 1 · {g}만"))
d2 = df[df.leg_id.isin(M2)].copy()
d2["편도2+"] = [int(float(M2[k]["LANES"]) >= 2) for k in d2.leg_id]; d2["50이상"] = [int(float(M2[k]["MAX_SPD"]) >= 50) for k in d2.leg_id]
res += [fit(d2, [], "방법 2 · 통제 없음"), fit(d2, ["편도2+", "50이상"], "방법 2 · 차로·속도 통제")]
sub = [fit(d2[(d2["편도2+"] == a) & (d2["50이상"] == b_)], [], f"방법 2 · {'편도 2+' if a else '편도 1'}, {'50 이상' if b_ else '50 미만'}") for a, b_ in ((0, 0), (0, 1), (1, 0), (1, 1))]
o = sorted(range(4), key=lambda i: sub[i]["p"]); run = 0
for j, i in enumerate(o): run = max(run, min(1.0, (4 - j) * sub[i]["p"])); sub[i]["p_Holm(4유형)"] = run
res += sub
for r in res: r["p"] = f"{r['p']:.3g}"; r["p_Holm(4유형)"] = f"{r['p_Holm(4유형)']:.3g}" if "p_Holm(4유형)" in r else ""
out = M1 / ("13_측정위치_민감도_결과" + ("_검수전" if INCL else "") + ".csv")
with open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in res for k in r))); w.writeheader(); w.writerows(res)
for r in res: print(r)

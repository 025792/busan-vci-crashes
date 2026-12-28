# -*- coding: utf-8 -*-
"""15 추가 분석 (12/3 23:38 연구 요청 1·2·6·7: '적절하게 할 수 있는 모든 방법으로 일단 한 번 분석')
목적
  1) 방법 2 '편도 1·50 이상'에서 평균 차(사고 기준)는 유의, 음이항은 비유의 → 같은 자료를 여러 방법으로 다시 봄
  2) 결과 제시용: 4개 자료 변형(기본 / 검수 제외 포함 / 측정 위치 통일 / 통일+검수 제외 포함) × 모든 방법 한 표
  6) 결측(사진 없음)이 사고 유무에 따라 다른지(Hughes et al., 2019, D-3: 결측이 결과변수에 따라 달라지면 완전사례분석이 치우칠 수 있음)
  7) VCI와 식생의 관계: 식생 비율 통제, 식생을 뺀 VCI(10개 클래스 엔트로피)
방법(근거)
  · 평균 차 + 교차로 군집 표준오차, t(G−1) (Abadie et al., 2017, D-9) — 기존 10e와 같은 값
  · 로지스틱(사고 유무, 접근로 단위) / 로지스틱(사고 지점 vs 사고 없는 접근로 = 위치 기반 환자-대조, Mooney et al., C-13; Kaplan & Prato, C-12)
  · 음이항·포아송·영과잉 음이항(Lord & Mannering, 2010, D-6) — 영과잉은 D-6이 이론적 문제를 지적하므로 참고로만
  · 사고 있는 접근로만의 건수(0 절단 음이항): '사고가 났을 때 몇 건' 부분
  · EPDO 트위디(Smyth & Jørgensen, 2002, D-14), 지수는 12d 추정값(방법 1 1.65, 방법 2 1.70) 고정
  · 역확률 가중(IPW, D-3): 사진이 있을 확률(사고 유무·통제 변수로 로지스틱)의 역수로 가중한 음이항
  · 표준오차는 모두 교차로 군집(D-9). 4유형은 같은 변형·방법 안에서 Holm(D-15)
출력: 3_결과/15_추가분석_결과.csv, 15_결측_완전사례_결과.csv (venv python3로 실행)"""
import csv, json, sys, math, warnings
from pathlib import Path
from collections import defaultdict
import numpy as np, pandas as pd
import statsmodels.api as sm
from statsmodels.genmod.families import Tweedie, NegativeBinomial as NBfam
from statsmodels.genmod.families.links import Log
warnings.filterwarnings("ignore")
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"; R9 = V2 / "09_GSV_신규교차로/3_결과"
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
G = {"motorway": "간선", "trunk": "간선", "primary": "간선", "secondary": "보조간선", "tertiary": "집산"}
LEGS = {l["leg_id"]: dict(osm=str(I["osm_id"]), 등급=G.get((l.get("highway") or "").replace("_link", ""), "국지")) for I in json.load(open(M1 / "10_M1_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"]}
M2 = {l["leg_id"]: l for I in json.load(open(V2 / "11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
OUTL = {r["leg_id"] for r in rc(M1 / "10_M1_10_진출전용_접근로.csv")}
CNT = defaultdict(int); EP = defaultdict(float)
for r in rc(M1 / "10_M1_04_사고배정.csv"): CNT[r["leg_id"]] += 1; EP[r["leg_id"]] += float(r["EPDO_TAAS"] or 0)
# 사진별 클래스 비율 → 식생 몫(정적 11개 합 = 1로 맞춘 뒤), 식생 뺀 10개 엔트로피
ST = ["road", "sidewalk", "building", "wall", "fence", "pole", "traffic light", "traffic sign", "vegetation", "terrain", "sky"]
CR = {}
for f in (R9 / "09_GSV_05_영상별_클래스비율.csv", M1 / "10_M1_05_영상별_클래스비율.csv", M1 / "13_중심_05_영상별_클래스비율.csv"):
    if f.exists():
        for r in rc(f):
            a = np.array([float(r[c] or 0) for c in ST]); s = a.sum()
            if s <= 0: continue
            p = a / s; veg = p[8]; q = np.delete(p, 8); q = q[q > 0] / q[q > 0].sum() if q.sum() > 0 else q
            CR[r["image"]] = (veg, float(-(q * np.log2(q)).sum()) if len(q) else 0.0)
print(f"클래스 비율 사진 {len(CR):,}장", flush=True)
A07 = rc(M1 / "10_M1_07_사고별_VCI.csv"); Z07 = rc(M1 / "10_M1_07_사고없는접근로_VCI.csv")
# 측정 위치 통일(13과 같은 판정 순서)
J = {}
for f in ["10_M1_자동판정.csv", "13_중심전체_자동판정_추가.csv", "09_GSV_06_사진검수_판정.csv", "09_GSV_07_저VCI_재검수_노출이상삭제.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_10_추가_검수_판정.csv", "10_M1_검수_판정.csv"]:
    for d in (R9, M1):
        if (d / f).exists():
            for r in rc(d / f): J[r["image"]] = r.get("판정", "")
C13 = [r for r in rc(M1 / "13_중심_05_행별_VCI.csv") if r["leg_id"] not in OUTL and r["VCI_static11"] and r["image"] in J]

def build(var):
    """접근로 자료(df)와 지점 자료(pt: 사고 지점 사진 = 1, 사고 없는 접근로 사진 = 0)"""
    incl = var.endswith("검수전")
    ok = lambda st: st == "완료" or (incl and st.startswith("검수 제외"))
    leg_img = defaultdict(list); pts = []
    if var.startswith("기본"):
        for r in A07:
            if ok(r["상태"]) and r["VCI_static11"]:
                leg_img[r["leg_id"]].append((float(r["VCI_static11"]), r["image"])); pts.append((r["leg_id"], 1, float(r["VCI_static11"]), r["image"]))
        for r in Z07:
            if ok(r["상태"]) and r["VCI_static11"] and CNT.get(r["leg_id"], 0) == 0:
                leg_img[r["leg_id"]].append((float(r["VCI_static11"]), r["image"])); pts.append((r["leg_id"], 0, float(r["VCI_static11"]), r["image"]))
    else:   # 측정 위치 통일: 모든 접근로 = 교차로 중심 기준 사진 1장
        for r in C13:
            if J[r["image"]] == "적합" or incl: leg_img[r["leg_id"]] = [(float(r["VCI_static11"]), r["image"])]
    rows = []
    for k, L in leg_img.items():
        if k in OUTL or k not in LEGS: continue
        n = CNT.get(k, 0)
        if var.startswith("기본") and n and not any(True for _ in L): continue
        vs = [v for v, _ in L]; cr = [CR[i] for _, i in L if i in CR]
        rows.append(dict(leg_id=k, osm=LEGS[k]["osm"], 등급=LEGS[k]["등급"], y=n, e=EP.get(k, 0.0), vci=float(np.mean(vs)),
                         veg=float(np.mean([c[0] for c in cr])) if cr else np.nan, vci10=float(np.mean([c[1] for c in cr])) if cr else np.nan))
    df = pd.DataFrame(rows); df["case"] = (df.y > 0).astype(int)
    pt = pd.DataFrame([dict(leg_id=k, osm=LEGS[k]["osm"], case=c, vci=v) for k, c, v, _ in pts if k in LEGS and k not in OUTL]) if pts else None
    return df, pt

def add_ctrl(d):
    for g in ("보조간선", "집산", "국지"): d[f"등급_{g}"] = (d.등급 == g).astype(int)
    d["m2"] = d.leg_id.isin(M2).astype(int)
    d["편도2+"] = [int(float(M2[k]["LANES"]) >= 2) if k in M2 else 0 for k in d.leg_id]; d["50이상"] = [int(float(M2[k]["MAX_SPD"]) >= 50) if k in M2 else 0 for k in d.leg_id]
    return d
C1 = ["등급_보조간선", "등급_집산", "등급_국지"]; C2 = ["편도2+", "50이상"]
def subsets(d):
    out = [("방법 1 · 통제 없음", d, []), ("방법 1 · 도로 등급 통제", d, C1)] + [(f"방법 1 · {g}만", d[d.등급 == g], []) for g in ("간선", "보조간선", "집산", "국지")]
    d2 = d[d.m2 == 1]
    out += [("방법 2 · 통제 없음", d2, []), ("방법 2 · 차로·속도 통제", d2, C2)]
    out += [(f"방법 2 · {'편도 2+' if a else '편도 1'}, {'50 이상' if b else '50 미만'}", d2[(d2["편도2+"] == a) & (d2["50이상"] == b)], []) for a, b in ((0, 0), (0, 1), (1, 0), (1, 1))]
    return out
def X_(d, ctrl, col="vci", extra=()):
    z = (d[col] - d[col].mean()) / d[col].std(); X = pd.DataFrame({"x": z.values})
    for c in list(ctrl) + list(extra): X[c] = d[c].astype(float).values
    return sm.add_constant(X, has_constant="add")
def grp(d): return pd.factorize(d.osm)[0]
def res(m, i=1, expo=True):
    b, se, p = float(m.params.iloc[i] if hasattr(m.params, "iloc") else m.params[i]), float(m.bse.iloc[i] if hasattr(m.bse, "iloc") else m.bse[i]), float(m.pvalues.iloc[i] if hasattr(m.pvalues, "iloc") else m.pvalues[i])
    f = (lambda v: math.exp(v)) if expo else (lambda v: v)
    return f(b), f(b - 1.96 * se), f(b + 1.96 * se), p
TW = {"방법 1": 1.65, "방법 2": 1.70}
OUT = []
def put(var, name, meth, n, est, lo, hi, p, note=""):
    OUT.append(dict(자료=var, 분석=name, 방법=meth, n=n, 추정=round(est, 4), CI=f"{lo:.3f}~{hi:.3f}", p=p, 비고=note))
ONLY = "--보완" in sys.argv   # 12/4: 영과잉·역확률 가중만 다시(첫 실행에서 두 방법 오류)
def run(var, df, pt):
    df = add_ctrl(df.copy())
    if ONLY:
        if var == "기본":
            for name, d, ctrl in subsets(df):
                d = d.dropna(subset=["vci"]); g = grp(d); n = len(d); X = X_(d, ctrl)
                try:
                    from statsmodels.discrete.count_model import ZeroInflatedNegativeBinomialP
                    m = ZeroInflatedNegativeBinomialP(d.y.values, X, exog_infl=X, inflation="logit").fit(disp=0, maxiter=1000, method="bfgs", cov_type="cluster", cov_kwds={"groups": g})
                    pn = list(m.params.index)
                    put(var, name, "영과잉 음이항: 건수 부분 IRR", n, *res(m, i=pn.index("x")), note="참고(D-6 주의)")
                    put(var, name, "영과잉 음이항: 0 상태 부분 OR", n, *res(m, i=pn.index("inflate_x")), note="참고(D-6 주의)")
                except Exception as ex: print("ZINB", name, str(ex)[:120])
        return df
    if pt is not None:
        pt = pt.merge(df[["leg_id", "등급", "m2", "편도2+", "50이상"]], on="leg_id", how="inner")
    for name, d, ctrl in subsets(df):
        d = d.dropna(subset=["vci"]); g = grp(d); n = len(d)
        if n < 30 or d.case.nunique() < 2: continue
        try:   # ① 평균 차(사고 접근로 − 사고 없는 접근로), 군집 t(G−1)
            m = sm.OLS(d.vci.values, sm.add_constant(d.case.values.astype(float))).fit(cov_type="cluster", cov_kwds={"groups": g}, use_t=True)
            put(var, name, "① 평균 차(접근로)", n, *res(m, expo=False), note=f"사고 {int(d.case.sum())} / 없음 {int((1 - d.case).sum())}")
        except Exception as ex: print("①", name, ex)
        try:
            m = sm.Logit(d.case.values, X_(d, ctrl)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": g})
            put(var, name, "로지스틱 사고 유무(접근로) OR", n, *res(m))
        except Exception as ex: print("logit", name, ex)
        if pt is not None and not ctrl:
            sel = {"방법 1 · 통제 없음": pt}
            q = pt
            if name.startswith("방법 1 · ") and name.endswith("만"): q = pt[pt.등급 == name.split(" · ")[1][:-1]]
            elif name.startswith("방법 2"):
                q = pt[pt.m2 == 1]
                if "편도" in name:
                    a = int("편도 2+" in name); b = int("50 이상" in name); q = q[(q["편도2+"] == a) & (q["50이상"] == b)]
            if len(q) > 30 and q.case.nunique() == 2:
                gq = grp(q)
                try:
                    m = sm.OLS(q.vci.values, sm.add_constant(q.case.values.astype(float))).fit(cov_type="cluster", cov_kwds={"groups": gq}, use_t=True)
                    put(var, name, "② 평균 차(사고 기준)", len(q), *res(m, expo=False), note=f"사고 {int(q.case.sum())} / 없음 {int((1 - q.case).sum())}")
                    zq = (q.vci - q.vci.mean()) / q.vci.std()
                    m = sm.Logit(q.case.values, sm.add_constant(zq.values)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": gq})
                    put(var, name, "로지스틱 사고 지점 vs 사고 없는 접근로 OR", len(q), *res(m))
                    # θ(크기만): 사고 쪽 VCI가 더 클 확률
                    a_ = np.sort(q.vci[q.case == 0].values); b_ = q.vci[q.case == 1].values
                    th = (np.searchsorted(a_, b_, "left") + np.searchsorted(a_, b_, "right")).sum() / 2 / (len(a_) * len(b_))
                    put(var, name, "θ ② (크기만)", len(q), th, th, th, np.nan)
                except Exception as ex: print("②", name, ex)
        a_ = np.sort(d.vci[d.case == 0].values); b_ = d.vci[d.case == 1].values
        th = (np.searchsorted(a_, b_, "left") + np.searchsorted(a_, b_, "right")).sum() / 2 / (len(a_) * len(b_)); put(var, name, "θ ① (크기만)", n, th, th, th, np.nan)
        X = X_(d, ctrl)
        try:
            m = sm.NegativeBinomial(d.y.values, X).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": g}); alpha = float(m.params.iloc[-1])
            put(var, name, "음이항 IRR", n, *res(m), note=f"alpha {alpha:.3f}")
        except Exception as ex: print("NB", name, ex); alpha = 1.0
        try:
            m = sm.Poisson(d.y.values, X).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": g}); put(var, name, "포아송 IRR", n, *res(m))
        except Exception as ex: print("Pois", name, ex)
        dp = d[d.y > 0]
        if len(dp) > 30:
            try:
                from statsmodels.discrete.truncated_model import TruncatedLFNegativeBinomialP
                m = TruncatedLFNegativeBinomialP(dp.y.values, X_(dp, ctrl), truncation=0).fit(disp=0, maxiter=500, method="bfgs", cov_type="cluster", cov_kwds={"groups": grp(dp)})
                put(var, name, "사고 있는 접근로만 건수(0 절단 음이항) IRR", len(dp), *res(m))
            except Exception as ex:
                try:
                    m = sm.NegativeBinomial(dp.y.values, X_(dp, ctrl)).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": grp(dp)})
                    put(var, name, "사고 있는 접근로만 건수(음이항, 절단 아님) IRR", len(dp), *res(m), note=f"절단 모형 실패: {str(ex)[:40]}")
                except Exception as ex2: print("trunc", name, ex2)
        if var == "기본":
            try:
                from statsmodels.discrete.count_model import ZeroInflatedNegativeBinomialP
                m = ZeroInflatedNegativeBinomialP(d.y.values, X, exog_infl=X, inflation="logit").fit(disp=0, maxiter=1000, method="bfgs", cov_type="cluster", cov_kwds={"groups": g})
                pn = list(m.params.index)   # 12/4 수정: 계수 위치를 이름으로 찾음
                put(var, name, "영과잉 음이항: 건수 부분 IRR", n, *res(m, i=pn.index("x")), note="참고(D-6 주의)")
                put(var, name, "영과잉 음이항: 0 상태 부분 OR", n, *res(m, i=pn.index("inflate_x")), note="참고(D-6 주의)")
            except Exception as ex: print("ZINB", name, str(ex)[:80])
        try:
            pw = TW[name[:4]]
            m = sm.GLM(d.e.values, X, family=Tweedie(var_power=pw, link=Log())).fit(cov_type="cluster", cov_kwds={"groups": g})
            put(var, name, f"EPDO 트위디(p={pw}) 비율", n, *res(m))
        except Exception as ex: print("TW", name, ex)
        dv = d.dropna(subset=["veg", "vci10"])
        if len(dv) > 30:
            try:
                dv = dv.copy(); dv["zveg"] = (dv.veg - dv.veg.mean()) / dv.veg.std()
                m = sm.NegativeBinomial(dv.y.values, X_(dv, ctrl, extra=["zveg"])).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": grp(dv)})
                put(var, name, "음이항 IRR (식생 비율 통제)", len(dv), *res(m), note=f"식생 1SD IRR {math.exp(float(m.params.iloc[-2])):.3f}")
                m = sm.NegativeBinomial(dv.y.values, X_(dv, ctrl, col="vci10")).fit(disp=0, maxiter=300, cov_type="cluster", cov_kwds={"groups": grp(dv)})
                put(var, name, "음이항 IRR (식생 뺀 VCI, 10개 클래스)", len(dv), *res(m), note=f"VCI–식생 뺀 VCI 상관 {np.corrcoef(dv.vci, dv.vci10)[0, 1]:.2f}")
                put(var, name, "VCI–식생 비율 상관(피어슨)", len(dv), float(np.corrcoef(dv.vci, dv.veg)[0, 1]), np.nan, np.nan, np.nan)
            except Exception as ex: print("veg", name, ex)
    return df
ALL_LEGS = add_ctrl(pd.DataFrame([dict(leg_id=k, osm=v["osm"], 등급=v["등급"], y=CNT.get(k, 0)) for k, v in LEGS.items() if k not in OUTL]))
ALL_LEGS["case"] = (ALL_LEGS.y > 0).astype(int)
MISS = []
def ipw(var, df):
    """역확률 가중 음이항(D-3): 사진 있음 ~ 사고 유무 + 통제 변수(분석 단위별로 따로)"""
    have = set(df.leg_id)
    A = ALL_LEGS.copy(); A["have"] = A.leg_id.isin(have).astype(int)
    D = df.set_index("leg_id")
    for name, d, ctrl in subsets(A):
        if len(d) < 50 or name.startswith("방법 1 · ") and name.endswith("만") and False: pass
        g = grp(d)
        try:
            Xm = sm.add_constant(d[["case"] + list(ctrl)].astype(float), has_constant="add")
            mm = sm.Logit(d.have.values, Xm).fit(disp=0, cov_type="cluster", cov_kwds={"groups": g})
            MISS.append(dict(자료=var, 분석=name, 접근로=len(d), 사진있음_사고=round(d.have[d.case == 1].mean(), 3), 사진있음_사고없음=round(d.have[d.case == 0].mean(), 3),
                             사고유무_OR=round(math.exp(mm.params["case"]), 3), CI=f"{math.exp(mm.params['case'] - 1.96 * mm.bse['case']):.3f}~{math.exp(mm.params['case'] + 1.96 * mm.bse['case']):.3f}", p=float(mm.pvalues["case"])))
            pr = pd.Series(np.asarray(mm.predict(Xm)), index=d.leg_id.values)   # 12/4 수정: 원래 인덱스 Series → 값만
            dd = d[d.have == 1].copy(); dd = dd.join(D[["vci", "e"]], on="leg_id"); dd["w"] = 1 / pr.loc[dd.leg_id].values
            X = X_(dd, ctrl); gg = grp(dd)
            a0 = sm.NegativeBinomial(dd.y.values, X).fit(disp=0, maxiter=300).params.iloc[-1]
            m = sm.GLM(dd.y.values, X, family=NBfam(alpha=float(a0)), var_weights=dd.w.values).fit(cov_type="cluster", cov_kwds={"groups": gg})
            put(var, name, "역확률 가중 음이항 IRR (D-3)", len(dd), *res(m), note=f"가중치 범위 {dd.w.min():.2f}~{dd.w.max():.2f}")
        except Exception as ex: print("IPW", name, ex)
for var in ("기본", "기본_검수전", "중심통일", "중심통일_검수전"):
    print(f"=== {var}", flush=True)
    df, pt = build(var)
    print(f"접근로 {len(df):,} · 사고 합 {int(df.y.sum()):,}" + (f" · 지점 {len(pt):,}" if pt is not None else ""), flush=True)
    df = run(var, df, pt); ipw(var, df)
R = pd.DataFrame(OUT)
R["p_Holm(4유형)"] = ""
for (v, me), s in R[R.분석.str.contains("편도")].groupby(["자료", "방법"]):
    s = s.dropna(subset=["p"]).sort_values("p"); run_ = 0
    for j, (i, r) in enumerate(s.iterrows()): run_ = max(run_, min(1.0, (len(s) - j) * r.p)); R.loc[i, "p_Holm(4유형)"] = f"{run_:.3g}"
R["p"] = R.p.map(lambda x: "" if pd.isna(x) else f"{x:.3g}")
R.to_csv(M1 / ("15_추가분석_보완.csv" if ONLY else "15_추가분석_결과.csv"), index=False, encoding="utf-8-sig")
Mi = pd.DataFrame(MISS); Mi["p"] = Mi.p.map(lambda x: f"{x:.3g}"); Mi.to_csv(M1 / ("15_결측_완전사례_보완.csv" if ONLY else "15_결측_완전사례_결과.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 2000); pd.set_option("display.max_colwidth", 40)
print(R[R.자료 == "기본"].to_string()); print(Mi.to_string())
print("끝 — 15_추가분석_결과.csv / 15_결측_완전사례_결과.csv")

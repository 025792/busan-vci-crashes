# -*- coding: utf-8 -*-
"""16 사고 난 접근로만: VCI–사고 건수, VCI–EPDO 상관 (연구 결정 '사고 난 접근로만으로 VCI–사고 수·EPDO 상관(피어슨 등)·R²')
대상: 12_접근로별_사고건수_VCI.csv 중 사고건수 ≥ 1 (방법 1 4,600개, 방법 2 2,256개 = 유형 4개)
  · 피어슨 r, R² = r² (연구 결정)
  · 스피어만 ρ (순위상관, Spearman, 1904, D-18): 사고 건수·EPDO가 한쪽으로 치우친 값이라 순위로도 확인
  · p: 같은 교차로의 접근로는 서로 독립이 아님 → z점수(또는 순위의 z점수) 단순회귀 기울기(= 상관계수)에 교차로 군집 표준오차, t(G−1), 양측(Abadie et al., 2017, D-9)
  · 유형 4개는 Holm 보정(Aickin & Gensler, 1996, D-15). 유형 안 표본은 r 0.2 검출 최소 193개(Bujang & Baharum, 2016, D-10 표 1) 이상인지 표시
  · EPDO = 접근로 사고의 EPDO_TAAS 합(10_M1_04_사고배정.csv, TAAS 환산계수 W-5) — 12d와 같은 정의
사고 단위(1:1): 사고마다 사고 지점 사진 VCI 1개(10_M1_07_사고별_VCI.csv '완료') ↔ 그 사고 EPDO_TAAS. 같은 방식으로 상관 + VCI 구간(0.05)별 사고 건수
출력: 3_결과/16_상관_접근로.csv, 16_상관_사고단위.csv, 16_사고단위_VCI구간.csv"""
import csv, collections, math
from pathlib import Path
import numpy as np
M1 = Path(__file__).resolve().parent.parent / "3_결과"
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def rank(a):
    o = np.argsort(a, kind="mergesort"); r = np.empty(len(a)); r[o] = np.arange(1, len(a) + 1)
    s = np.sort(a); i = 0
    while i < len(a):   # 같은 값은 평균 순위
        j = i
        while j + 1 < len(a) and s[j + 1] == s[i]: j += 1
        if j > i: r[o[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return r
def tcdf2(t, df):   # 양측 p (t 분포, 정규 근사 보정 없이 수치 적분)
    x = df / (df + t * t)
    # 정칙화 불완전 베타 I_x(df/2, 1/2)
    a, b = df / 2, 0.5
    def betacf(a, b, x):
        qab, qap, qam = a + b, a + 1, a - 1; c, d = 1.0, 1 - qab * x / qap; d = 1 / d if abs(d) > 1e-30 else 1e30; h = d
        for m in range(1, 300):
            m2 = 2 * m; aa = m * (b - m) * x / ((qam + m2) * (a + m2)); d = 1 + aa * d; d = 1 / d if abs(d) > 1e-30 else 1e30; c = 1 + aa / c if abs(c) > 1e-30 else 1e30; h *= d * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2)); d = 1 + aa * d; d = 1 / d if abs(d) > 1e-30 else 1e30; c = 1 + aa / c if abs(c) > 1e-30 else 1e30; de = d * c; h *= de
            if abs(de - 1) < 1e-12: break
        return h
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    return math.exp(lb) * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - math.exp(lb) * betacf(b, a, 1 - x) / b
def clus(x, y, g):   # z(x), z(y) 단순회귀: 기울기 = r. 교차로 군집 표준오차(CR1), t(G−1)
    x = (x - x.mean()) / x.std(); y = (y - y.mean()) / y.std(); n = len(x)
    b = (x * y).sum() / (x * x).sum(); e = y - b * x
    G = collections.defaultdict(float)
    for xi, ei, gi in zip(x, e, g): G[gi] += xi * ei
    ng = len(G); meat = sum(v * v for v in G.values()); V = meat / (x * x).sum() ** 2 * ng / (ng - 1) * (n - 1) / (n - 1)
    se = math.sqrt(V); t = b / se; return b, se, t, tcdf2(abs(t), ng - 1), ng
def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0] * len(ps); m = len(ps); run = 0
    for k, i in enumerate(o): run = max(run, min(1, (m - k) * ps[i])); out[i] = run
    return out
R = [r for r in rc(M1 / "12_접근로별_사고건수_VCI.csv") if int(r["사고건수"]) > 0]
EP = collections.defaultdict(float)
for r in rc(M1 / "10_M1_04_사고배정.csv"): EP[r["leg_id"]] += float(r["EPDO_TAAS"] or 0)
groups = [("방법 1 전체", R), ("방법 2 전체", [r for r in R if r["방법2_대상"] == "예"])] + \
         [(f"방법 2 {t}", [r for r in R if r["방법2_유형"] == t]) for t in ("편도 1, 50 미만", "편도 1, 50 이상", "편도 2+, 50 미만", "편도 2+, 50 이상")]
rows = []
for name, d in groups:
    x = np.array([float(r["VCI"]) for r in d]); g = [r["osm_id"] for r in d]
    for yn, y in (("사고 건수", np.array([float(r["사고건수"]) for r in d])), ("EPDO", np.array([EP[r["leg_id"]] for r in d]))):
        b, se, t, p, ng = clus(x, y, g); rs, _, _, ps, _ = clus(rank(x), rank(y), g)
        rows.append(dict(대상=name, y=yn, 접근로=len(d), 교차로=ng, y평균=round(y.mean(), 4), 피어슨_r=round(b, 4), R2=round(b * b, 4), r_95CI=f"{b - 1.96 * se:.3f}~{b + 1.96 * se:.3f}",
                         p_군집=p, 스피어만_rho=round(rs, 4), p_스피어만_군집=ps, D10_193이상="예" if len(d) >= 193 else "아니오"))
for yn in ("사고 건수", "EPDO"):
    ix = [i for i, r in enumerate(rows) if r["y"] == yn and r["대상"].startswith("방법 2 편도")]
    for k, h in zip(ix, holm([rows[i]["p_군집"] for i in ix])): rows[k]["Holm_p"] = h
    for k, h in zip(ix, holm([rows[i]["p_스피어만_군집"] for i in ix])): rows[k]["Holm_p_스피어만"] = h
with open(M1 / "16_상관_접근로.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) + ["Holm_p", "Holm_p_스피어만"]); w.writeheader(); w.writerows(rows)
for r in rows: print(r["대상"], r["y"], r["접근로"], "r", r["피어슨_r"], "R2", r["R2"], "p", f"{r['p_군집']:.3g}", "rho", r["스피어만_rho"], f"{r['p_스피어만_군집']:.3g}", "Holm", r.get("Holm_p", ""))
# 사고 단위
A = [r for r in rc(M1 / "10_M1_07_사고별_VCI.csv") if r["상태"] == "완료"]
M2t = {r["leg_id"]: r["방법2_유형"] for r in rc(M1 / "12_접근로별_사고건수_VCI.csv")}
out = []
for name, d in [("방법 1 전체", A), ("방법 2 전체", [a for a in A if a["방법2_대상"] == "예"])] + [(f"방법 2 {t}", [a for a in A if a["방법2_대상"] == "예" and M2t.get(a["leg_id"]) == t]) for t in ("편도 1, 50 미만", "편도 1, 50 이상", "편도 2+, 50 미만", "편도 2+, 50 이상")]:
    x = np.array([float(a["VCI_static11"]) for a in d]); y = np.array([float(a["EPDO_TAAS"] or 0) for a in d]); g = [a["osm_id"] for a in d]
    b, se, t, p, ng = clus(x, y, g); rs, _, _, ps, _ = clus(rank(x), rank(y), g)
    out.append(dict(대상=name, 사고=len(d), 교차로=ng, EPDO평균=round(y.mean(), 4), 피어슨_r=round(b, 4), R2=round(b * b, 5), p_군집=p, 스피어만_rho=round(rs, 4), p_스피어만_군집=ps))
ix = [i for i, r in enumerate(out) if r["대상"].startswith("방법 2 편도")]
for k, h in zip(ix, holm([out[i]["p_군집"] for i in ix])): out[k]["Holm_p"] = h
with open(M1 / "16_상관_사고단위.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()) + ["Holm_p"]); w.writeheader(); w.writerows(out)
for r in out: print("[사고]", r["대상"], r["사고"], "r", r["피어슨_r"], "R2", r["R2"], "p", f"{r['p_군집']:.3g}", "rho", r["스피어만_rho"], f"{r['p_스피어만_군집']:.3g}", r.get("Holm_p", ""))
E2 = np.round(np.arange(0, 3.5001, 0.05), 2)
with open(M1 / "16_사고단위_VCI구간.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["VCI_구간_시작", "VCI_구간_끝", "방법1_사고", "방법1_EPDO합", "방법2_사고", "방법2_EPDO합"])
    for lo, hi in zip(E2[:-1], E2[1:]):
        s1 = [a for a in A if lo <= float(a["VCI_static11"]) < hi]; s2 = [a for a in s1 if a["방법2_대상"] == "예"]
        w.writerow([lo, hi, len(s1), round(sum(float(a["EPDO_TAAS"] or 0) for a in s1), 4), len(s2), round(sum(float(a["EPDO_TAAS"] or 0) for a in s2), 4)])
print("저장")

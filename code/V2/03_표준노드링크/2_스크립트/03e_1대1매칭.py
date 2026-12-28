"""
03e OSM 교차로 ↔ 표준노드 1:1 매칭 (03d의 중복 해소)
규칙: MAXD 이내 모든 (OSM 교차로, 표준노드 101~106) 쌍을 거리 순으로 정렬해, 둘 다 아직 안 쓰인 쌍부터 짝지음(탐욕적 1:1).
      → 표준노드 하나에 OSM 교차로 하나, OSM 교차로 하나에 표준노드 하나
"""
import csv, math
from pathlib import Path
from collections import defaultdict, Counter
V2 = Path(__file__).resolve().parents[2]
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
src = (V2 / "02_OSM/2_스크립트/02b_교차로_갈래수_재분류.py").read_text(encoding="utf-8"); g = {"math": math, "np": __import__("numpy")}
exec(src[src.index("A_, F_"):src.index("# ---------- 1)")], g); tm = g["tm"]
T = [r for r in rc(V2 / ("02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_" + (__import__("sys").argv[1] if len(__import__("sys").argv) > 1 else "tol10_th45") + ".csv")) if r["type"] != "교차로 아님"]
N = [r for r in rc(V2 / "03_표준노드링크/3_결과/03d_표준노드_부산.csv") if r["NODE_TYPE"] == "101"]   # 101 = 도로교차점(서울시 TOPIS 노드 자료). 102~106은 시종점·속성변화점·시설물·행정경계·연결로접속부
import numpy as np, sys as _s
MAXD = float(_s.argv[2]) if len(_s.argv) > 2 else 50.0   # 13.4 = 육안 확정 469곳에서 가장 가까운 101 노드까지 거리의 중앙값 5.93 + 3 × MAD 2.47 (Leys et al., 2019) (확인: 사람 판정 1,283곳 기준 14.7)
bx, by = tm(np.array([float(r["lat"]) for r in T]), np.array([float(r["lon"]) for r in T]), lat0=38.0, lon0=127.0, k0=1.0, FE=200000, FN=600000)
grid = defaultdict(list)
for j, n in enumerate(N): grid[(int(float(n["x"]) // 50), int(float(n["y"]) // 50))].append(j)
pairs = []
for i, (x, y) in enumerate(zip(bx, by)):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for j in grid.get((int(x // 50) + dx, int(y // 50) + dy), []):
                d = math.hypot(float(N[j]["x"]) - x, float(N[j]["y"]) - y)
                if d <= MAXD: pairs.append((d, i, j))
ui, uj, M = set(), set(), {}
for d, i, j in sorted(pairs):
    if i in ui or j in uj: continue
    ui.add(i); uj.add(j); M[i] = (N[j]["NODE_ID"], N[j]["NODE_TYPE"], round(d, 1))
out = []
for i, r in enumerate(T):
    m = M.get(i); out.append(dict(osm_id=r["osm_id"], type=r["type"], n_legs=r["n_legs"], lat=r["lat"], lon=r["lon"], 구_코드=r["구_코드"],
                                  MOCT_NODE_ID=m[0] if m else "", MOCT_NODE_TYPE=m[1] if m else "", match_m=m[2] if m else "", 이전_MOCT_NODE_ID=""))
with open(V2 / ("03_표준노드링크/3_결과/03e_OSM교차로_표준노드_1대1_" + (__import__("sys").argv[1] if len(__import__("sys").argv) > 1 else "tol10_th45") + f"_{MAXD:g}m.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
tot = Counter(r["type"] for r in out); mt = Counter(r["type"] for r in out if r["MOCT_NODE_ID"])
for t in ("3지", "4지", "다지(5+)"): print(t, tot[t], mt[t], round(mt[t] / tot[t] * 100, 1))
print("합계", sum(tot.values()), sum(mt.values()), round(sum(mt.values()) / sum(tot.values()) * 100, 1))
ch = Counter(("유지" if r["MOCT_NODE_ID"] == r["이전_MOCT_NODE_ID"] else "다른 노드" if r["MOCT_NODE_ID"] and r["이전_MOCT_NODE_ID"] else "대응 해제" if r["이전_MOCT_NODE_ID"] else "새로 대응" if r["MOCT_NODE_ID"] else "계속 미대응") for r in out)
print(dict(ch))
tg = set() if True else {r["osm_id"] for r in rc(V2 / "02_OSM/3_결과/02e_육안검수/02e_육안검수_대상.csv")}
print("검수 대상 2,867곳 중 1:1에서도 대응", sum(1 for r in out if r["osm_id"] in tg and r["MOCT_NODE_ID"]))

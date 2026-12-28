"""
02d (12/5 14시 연구 결정 '규칙 보강 채택' — 이전 판: 02d_OSM_교차로_위상병합_백업_규칙보강전_1205.py)
02d2 (12/5 연구 결정: 규칙 보강 후 재분류) = 02d + 규칙 2개
  R1 버스 전용로(highway=busway)는 갈래로 세지 않음(일반 차량이 들어오지 않는 길)
  R2 분리도로 짝을 맞춘 뒤, 방향 차이 PHI° 미만인 두 갈래는 1갈래(같은 방향의 길이 두 선으로 그려진 경우). PHI = 10(02k 의심 기준, 본 연구 설정)
  osm_id는 02d와 같음(병합 단계는 그대로). 출력 02d_위상병합/02d2_OSM_교차로_{TAG}_r2.csv
02d OSM 교차로 추출 — 근거 있는 방법으로 다시 (02·02b 대체)

근거
- 도로 범위: OSMnx network_type="drive" 필터(차량이 다닐 수 있는 공개 도로). 1_입력/02d_OSM_drive_쿼리.md
- 교차로 정의: 실제 도로 구간(street)이 3개 이상 연결된 노드 (OSMnx count_streets_per_node·intersection_count,
  Boeing 2025). 막다른 끝(1개)·중간점(2개)은 교차로 아님
- 한 교차로의 여러 노드 합치기: Boeing(2025)의 위상 병합 — 노드마다 반경 TOL 버퍼를 그려 겹치는 노드 묶음을 만든 뒤,
  그 안에서 도로로 직접 이어진 노드만 합침(고가·지하차도처럼 가깝지만 연결 안 된 노드는 안 합침).
  TOL = 10m (Boeing 2021, Geographical Analysis) — 12/1 확정
- 갈래 수: 합친 교차로 밖으로 나가는 도로 구간 수. 단,
  · 상·하행이 일방통행 선 2개로 그려진 분리도로는 한 갈래로 합침 (FHWA MIRE 2.0: 중앙분리대는 접근로의 속성, 요소 143)
    (두 갈래가 모두 일방통행, 하나는 들어오고 하나는 나가며, 방향 차이 ≤ THETA)
  · 연결로(*_link: 램프·우회전 도류로)는 갈래로 세지 않음 (MIRE 2.0: 우회전 도류화·슬립차로는 접근로의 속성, 요소 138·160)
- 부산 경계: 통계청 시군구 경계(코드 21) — 03 코드와 같음
사용: python3 02d_OSM_교차로_위상병합.py [TOL=10] [THETA=45]
"""
import json, math, sys, struct
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from matplotlib.path import Path as MPath

V2 = Path(__file__).resolve().parents[2]
IN = V2 / "02_OSM/1_입력/02d_OSM_drive_부산_20261130.json"
OUT = V2 / "02_OSM/3_결과/02d_위상병합"; OUT.mkdir(parents=True, exist_ok=True)
TOL = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
THETA = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
PHI = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0
BUS = (sys.argv[4] if len(sys.argv) > 4 else "1") == "1"
R = 30.0
TAG = f"tol{TOL:g}_th{int(THETA)}"

src = (V2 / "02_OSM/2_스크립트/02b_교차로_갈래수_재분류.py").read_text()
exec(src[src.index("A_, F_"):src.index("# ---------- 1)")])          # tm()
exec(src[src.index("import struct"):src.index("recs = read_dbf")])   # read_dbf, read_shp, SHP

D = json.load(open(IN, encoding="utf-8"))
LL = {e["id"]: (e["lat"], e["lon"]) for e in D["elements"] if e["type"] == "node"}
ids = np.array(list(LL)); X, Y = tm(np.array([LL[i][0] for i in ids]), np.array([LL[i][1] for i in ids]))
XY = {int(i): (x, y) for i, x, y in zip(ids, X, Y)}
nb = defaultdict(set); flow = {}; ekind = {}; ehw = {}
for w in (e for e in D["elements"] if e["type"] == "way"):
    t = w.get("tags", {}); ns = [n for n in w["nodes"] if n in XY]; hw = t.get("highway", "")
    ow = t.get("oneway")
    if t.get("junction") in ("roundabout", "circular") or (hw in ("motorway",) and ow is None): ow = "yes"
    link = hw.endswith("_link") or hw == "link"
    for a, b in zip(ns[:-1], ns[1:]):
        if a == b: continue
        nb[a].add(b); nb[b].add(a)
        fa, fb = ("f", "b") if ow == "yes" else ("b", "f") if ow == "-1" else ("t", "t")
        for k, v in (((a, b), fa), ((b, a), fb)):
            flow[k] = v if k not in flow or flow[k] == v else "t"
            ekind[k] = "link" if link and ekind.get(k, "link") == "link" else "main"
            ehw[k] = hw if ehw.get(k, hw) == hw else ("busway" if hw == "busway" and ehw.get(k) == "busway" else "mixed")

deg = {n: len(s) for n, s in nb.items()}
J = [n for n in nb if deg[n] >= 3]; Jset = set(J)
print(f"[{TAG}] 노드 {len(nb):,} / 도로 구간 3개 이상 노드(교차로 노드) {len(J):,}")

# 단순화 간선: 교차로 노드에서 차수 2 노드를 따라 다음 비-2 노드까지
def walk(a, b):
    path = [a, b]; prev, cur = a, b
    while deg.get(cur, 0) == 2:
        nxt = [k for k in nb[cur] if k != prev]
        if not nxt or nxt[0] == path[0]: break
        prev, cur = cur, nxt[0]; path.append(cur)
    return path
# 1) 버퍼 겹침 묶음 (거리 ≤ 2·TOL)
par = {n: n for n in J}
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def un(a, b):
    ra, rb = f(a), f(b)
    if ra != rb: par[ra] = rb
cs = 2 * TOL; grid = defaultdict(list)
for n in J: grid[(int(XY[n][0] // cs), int(XY[n][1] // cs))].append(n)
for (gx, gy), l in grid.items():
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for m in grid.get((gx + dx, gy + dy), []):
                for n in l:
                    if n < m and math.dist(XY[n], XY[m]) <= cs: un(n, m)
spat = defaultdict(list)
for n in J: spat[f(n)].append(n)
# 2) 묶음 안에서 도로로 직접 이어진 노드만 합침 (위상 병합)
par2 = {n: n for n in J}
def f2(a):
    while par2[a] != a: par2[a] = par2[par2[a]]; a = par2[a]
    return a
for k, mem in spat.items():
    if len(mem) == 1: continue
    M = set(mem)
    for a in mem:
        for b in nb[a]:
            p = walk(a, b)
            if p[-1] in M and p[-1] != a:
                ra, rb = f2(a), f2(p[-1])
                if ra != rb: par2[ra] = rb
cl = defaultdict(list)
for n in J: cl[f2(n)].append(n)
print(f"   병합 후 교차로 {len(cl):,} (버퍼 묶음 {len(spat):,})")

def legs(mem):
    M = set(mem); cx = np.mean([XY[n][0] for n in M]); cy = np.mean([XY[n][1] for n in M]); out = {}
    for a in M:
        for b in nb[a]:
            p = walk(a, b)
            if p[-1] in M: continue                                   # 교차로 안 연결
            if ekind.get((a, b)) == "link": continue                  # 연결로는 갈래 아님
            if BUS and ehw.get((a, b)) == "busway": continue          # R1 버스 전용로는 갈래 아님
            q = p[-1]   # 갈래 방향 = 교차로(병합 노드)와 다음 노드를 잇는 방위 (OSMnx 간선 방위 방식, 12/1)
            brg = math.degrees(math.atan2(XY[q][0] - cx, XY[q][1] - cy)) % 360
            out.setdefault(p[-1], {   # 12/2 수정: 교차로 안 두 노드가 같은 바깥 노드로 바로 이어지면 같은 갈래(이전에는 2갈래로 중복 셈)
                            "brg": brg, "flow": {"f": "out", "b": "in", "t": "two"}[flow[(a, b)]]})
    out = list(out.values()); pairs = []
    for i in range(len(out)):
        for j in range(i + 1, len(out)):
            if {out[i]["flow"], out[j]["flow"]} == {"in", "out"}:
                d = abs((out[i]["brg"] - out[j]["brg"] + 180) % 360 - 180)
                if d <= THETA: pairs.append((d, i, j))
    used = set(); m = 0; grp = []
    for d, i, j in sorted(pairs):
        if i in used or j in used: continue
        used |= {i, j}; m += 1; grp.append([out[i]["brg"], out[j]["brg"]])
    grp += [[out[i]["brg"]] for i in range(len(out)) if i not in used]
    def cm(g): import cmath; return math.degrees(cmath.phase(sum(cmath.rect(1, math.radians(b)) for b in g))) % 360
    while True:   # R2 방향 차이 PHI 미만 갈래 합치기
        best = None
        for i in range(len(grp)):
            for j in range(i + 1, len(grp)):
                d = abs((cm(grp[i]) - cm(grp[j]) + 180) % 360 - 180)
                if d < PHI and (best is None or d < best[0]): best = (d, i, j)
        if best is None: break
        _, i, j = best; grp[i] += grp[j]; del grp[j]
    return cx, cy, len(out), len(grp), out

rows = []
for k, mem in cl.items():
    cx, cy, nraw, nleg, out = legs(mem)
    rows.append({"key": k, "x5179": cx, "y5179": cy, "lat": np.mean([LL[n][0] for n in mem]), "lon": np.mean([LL[n][1] for n in mem]),
                 "n_nodes": len(mem), "n_streets": nraw, "n_legs": nleg,
                 "brgs": ";".join(f"{g['brg']:.0f}{g['flow'][0]}" for g in sorted(out, key=lambda g: g["brg"]))})
T = pd.DataFrame(rows)
T["type"] = np.select([T.n_legs <= 2, T.n_legs == 3, T.n_legs == 4], ["교차로 아님", "3지", "4지"], "다지(5+)")
# 부산 경계
recs = read_dbf(str(SHP) + ".dbf"); shapes = read_shp(str(SHP) + ".shp")
bx, by = tm(T.lat.values, T.lon.values, lat0=38.0, lon0=127.0, k0=1.0, FE=200000, FN=600000)
pts = np.column_stack([bx, by]); ins = np.zeros(len(T), bool); T["구_코드"] = ""
for rec, shp in zip(recs, shapes):
    cd = rec["SIGUNGU_CD"].decode().strip()
    if not cd.startswith("21"): continue
    c = np.zeros(len(T), int)
    for ring in shp: c += MPath(ring).contains_points(pts)
    hit = c % 2 == 1; ins |= hit; T.loc[hit, "구_코드"] = cd
T = T[ins].reset_index(drop=True); T.insert(0, "osm_id", range(1, len(T) + 1)); T = T.drop(columns="key")
T.to_csv(OUT / f"02d_OSM_교차로_{TAG}.csv", index=False, encoding="utf-8-sig")
print(f"   부산 안 {len(T):,}"); print(T.type.value_counts().to_string())

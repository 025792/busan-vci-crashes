"""
02b 교차로 갈래 수 재분류 (02_OSM_교차로_추출.py 검증·대체)

문제: 02 코드는 노드를 지나는 '서로 다른 way 수'로 3지·4지를 나눔.
      길게 이어진 도로는 교차점을 지나도 way 1개 → 십자 교차로가 way 2개면 아예 빠지고,
      way 3개면 3지로 분류됨.
방법: 노드에서 실제로 뻗어 나가는 '갈래(도로 구간)' 수를 셈.
  1) 도로망: 02와 같은 입력·필터(area=yes, highway=service 제외)
  2) 교차점 = 서로 다른 이웃 노드가 3개 이상인 노드
  3) 25m 안의 교차점을 한 교차로로 묶음(02와 같은 기준, 단일 연결)
     로터리(junction=roundabout) 위 교차점은 로터리 하나로 묶고 '로터리'로 분류
  4) 교차로 밖으로 나가는 갈래를 따라가 중심에서 R(30m) 지점의 방향(방위각)을 구함
  5) 중앙분리 도로(상·하행이 일방통행 선 2개로 그려진 도로)는 한 갈래로 합침:
     두 갈래가 모두 일방통행이고 방향이 반대(하나는 들어오고 하나는 나감)이며
     방위각 차이가 THETA 이하
  6) 갈래 수 3 → 3지, 4 → 4지, 5 이상 → 다지, 2 이하 → 교차로 아님(분리도로 합류 등)
"""

import json, math, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from matplotlib.path import Path as MPath

V2 = Path(__file__).resolve().parents[2]
IN = V2 / "02_OSM/1_입력/02_OSM_도로망.json"
OUT = V2 / "02_OSM/3_결과/02b_갈래수_재분류"
OUT.mkdir(parents=True, exist_ok=True)
EPS = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0      # 묶음 거리(m), 02와 같음
THETA = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0    # 분리도로 합치기 각도(도)
R = 30.0                                                     # 갈래 방향을 재는 거리(m)
TAG = f"eps{int(EPS)}_th{int(THETA)}"

# ---------- 좌표: 위경도 → EPSG:5179(GRS80 TM, 원점 38N 127.5E, k0 0.9996, +1,000,000/+2,000,000)
A_, F_ = 6378137.0, 1 / 298.257222101
E2 = F_ * (2 - F_); EP2 = E2 / (1 - E2)
def tm(lat, lon, lat0=38.0, lon0=127.5, k0=0.9996, FE=1e6, FN=2e6):
    lat, lon = np.radians(lat), np.radians(lon); lat0r, lon0r = math.radians(lat0), math.radians(lon0)
    def M(p):
        return A_ * ((1 - E2/4 - 3*E2**2/64 - 5*E2**3/256) * p - (3*E2/8 + 3*E2**2/32 + 45*E2**3/1024) * np.sin(2*p)
                     + (15*E2**2/256 + 45*E2**3/1024) * np.sin(4*p) - (35*E2**3/3072) * np.sin(6*p))
    N = A_ / np.sqrt(1 - E2 * np.sin(lat)**2); T = np.tan(lat)**2; C = EP2 * np.cos(lat)**2; Aa = (lon - lon0r) * np.cos(lat)
    x = FE + k0 * N * (Aa + (1 - T + C) * Aa**3/6 + (5 - 18*T + T**2 + 72*C - 58*EP2) * Aa**5/120)
    y = FN + k0 * (M(lat) - M(lat0r) + N * np.tan(lat) * (Aa**2/2 + (5 - T + 9*C + 4*C**2) * Aa**4/24 + (61 - 58*T + T**2 + 600*C - 330*EP2) * Aa**6/720))
    return x, y

# ---------- 1) 도로망 (02와 같은 필터)
D = json.load(open(IN, encoding="utf-8"))
LL = {e["id"]: (e["lat"], e["lon"]) for e in D["elements"] if e["type"] == "node"}
ways = [e for e in D["elements"] if e["type"] == "way"
        and e.get("tags", {}).get("area") != "yes" and e.get("tags", {}).get("highway") != "service"]
ids = np.array(list(LL)); la = np.array([LL[i][0] for i in ids]); lo = np.array([LL[i][1] for i in ids])
X, Y = tm(la, lo); XY = {int(i): (x, y) for i, x, y in zip(ids, X, Y)}

nb = defaultdict(set)              # 이웃 노드
flow = {}                          # (u,v) → 'f' u→v만, 'b' v→u만, 't' 양방향
rbnode = {}                        # 로터리 위 노드 → 로터리 way id
for w in ways:
    t = w.get("tags", {}); ns = [n for n in w["nodes"] if n in XY]
    ow = t.get("oneway")
    if t.get("junction") == "roundabout" or (t.get("highway") == "motorway" and ow is None): ow = "yes"
    for n in ns:
        if t.get("junction") == "roundabout": rbnode[n] = w["id"]
    for a, b in zip(ns[:-1], ns[1:]):
        if a == b: continue
        nb[a].add(b); nb[b].add(a)
        if ow == "yes": fa, fb = "f", "b"
        elif ow == "-1": fa, fb = "b", "f"
        else: fa = fb = "t"
        for k, v in (((a, b), fa), ((b, a), fb)):
            flow[k] = v if k not in flow or flow[k] == v else "t"

J = [n for n in nb if len(nb[n]) >= 3]            # 교차점
Jset = set(J)
print(f"교차점(이웃 3개 이상): {len(J):,}")

# ---------- 2) 25m 단일 연결 묶음 + 로터리 묶음 (union-find)
par = {n: n for n in J}
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def u(a, b):
    ra, rb = f(a), f(b)
    if ra != rb: par[ra] = rb
grid = defaultdict(list)
for n in J:
    x, y = XY[n]; grid[(int(x // EPS), int(y // EPS))].append(n)
for (gx, gy), lst in grid.items():
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for m in grid.get((gx + dx, gy + dy), []):
                for n in lst:
                    if n < m and math.dist(XY[n], XY[m]) <= EPS: u(n, m)
rb_first = {}
for n in J:
    if n in rbnode:
        r = rbnode[n]
        if r in rb_first: u(n, rb_first[r])
        else: rb_first[r] = n
cl = defaultdict(list)
for n in J: cl[f(n)].append(n)
print(f"교차로(묶음 후): {len(cl):,}")

# ---------- 3) 갈래 추적
def legs_of(members):
    M = set(members); cx = np.mean([XY[n][0] for n in M]); cy = np.mean([XY[n][1] for n in M])
    out = []
    seen = set()
    for a in M:
        for b in nb[a]:
            if b in M or (a, b) in seen: continue
            seen.add((a, b))
            prev, cur, ok = a, b, True
            while True:
                if cur in M: ok = False; break               # 묶음 안으로 되돌아옴 = 내부 연결
                if cur in Jset or len(nb[cur]) != 2: break  # 다른 교차점·막다른 끝
                if math.dist(XY[cur], (cx, cy)) >= R: break
                nxt = [k for k in nb[cur] if k != prev][0]; prev, cur = cur, nxt
            if not ok: continue
            x, y = XY[cur]; brg = math.degrees(math.atan2(x - cx, y - cy)) % 360
            fl = flow.get((a, b), "t")
            out.append({"brg": brg, "flow": {"f": "out", "b": "in", "t": "two"}[fl],
                        "len": math.dist(XY[cur], (cx, cy)), "end": cur})
    # 같은 끝점으로 가는 갈래는 하나(교차로 안 작은 고리)
    uniq = {}
    for g in out: uniq.setdefault(g["end"], g)
    out = list(uniq.values())
    # 4) 분리도로 합치기: 일방통행 in/out 짝, 각도 차 ≤ THETA, 가까운 쌍부터
    pairs = []
    for i in range(len(out)):
        for j in range(i + 1, len(out)):
            if {out[i]["flow"], out[j]["flow"]} == {"in", "out"}:
                d = abs((out[i]["brg"] - out[j]["brg"] + 180) % 360 - 180)
                if d <= THETA: pairs.append((d, i, j))
    used = set(); merged = 0
    for d, i, j in sorted(pairs):
        if i in used or j in used: continue
        used |= {i, j}; merged += 1
    return cx, cy, len(out), len(out) - merged, merged, out

rows = []
for k, mem in cl.items():
    cx, cy, n_raw, n_leg, merged, out = legs_of(mem)
    rb = any(n in rbnode for n in mem)
    typ = "로터리" if rb else ("교차로 아님" if n_leg <= 2 else "3지" if n_leg == 3 else "4지" if n_leg == 4 else "다지(5+)")
    rows.append({"key": k, "x": cx, "y": cy, "n_nodes": len(mem), "n_raw_arms": n_raw, "n_legs": n_leg, "n_merged": merged,
                 "type": typ, "brgs": ";".join(f"{g['brg']:.0f}{g['flow'][0]}" for g in sorted(out, key=lambda g: g["brg"]))})
R_ = pd.DataFrame(rows)

# ---------- 5) 부산 경계 안만 (03 코드와 같은 통계청 시군구 경계, 코드 21로 시작)
import struct
SHP = V2.parent / "V1/002_행정구역_매칭/입력/시군구_경계_shp/BND_SIGUNGU_PG"
def read_dbf(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[4:8])[0]; hl, rl = struct.unpack("<HH", b[8:12])
    fl = []; o = 32
    while b[o] != 0x0D:
        fl.append((b[o:o+11].split(b"\0")[0].decode(), b[o+16])); o += 32
    recs = []
    for i in range(n):
        r = b[hl + i*rl + 1: hl + (i+1)*rl]; d = {}; q = 0
        for nm, ln in fl: d[nm] = r[q:q+ln]; q += ln
        recs.append(d)
    return recs
def read_shp(path):
    b = open(path, "rb").read(); o = 100; shapes = []
    while o < len(b):
        ln = struct.unpack(">i", b[o+4:o+8])[0] * 2; c = b[o+8:o+8+ln]; o += 8 + ln
        st = struct.unpack("<i", c[:4])[0]
        if st == 0: shapes.append([]); continue
        npart, npt = struct.unpack("<ii", c[36:44]); parts = list(struct.unpack(f"<{npart}i", c[44:44+4*npart])) + [npt]
        pts = np.frombuffer(c[44+4*npart:44+4*npart+16*npt], dtype="<f8").reshape(-1, 2)
        shapes.append([pts[parts[k]:parts[k+1]] for k in range(npart)])
    return shapes
recs = read_dbf(str(SHP) + ".dbf"); shapes = read_shp(str(SHP) + ".shp")
cc = next(c for c in ("SIGUNGU_CD", "SIG_CD", "SGG_CD") if c in recs[0])
la_, lo_ = tm_inv = None, None
# 교차로 좌표(5179)를 위경도 → 경계 좌표계(중부원점 2010: 38N 127E, k0 1, 200000/600000)로
LLc = {}
cent = R_[["x", "y"]].values
# 5179 → 위경도: 교차점 원좌표의 평균으로 다시 계산
R_["lat"] = [np.mean([LL[n][0] for n in cl[k]]) for k in R_["key"]]
R_["lon"] = [np.mean([LL[n][1] for n in cl[k]]) for k in R_["key"]]
bx, by = tm(R_.lat.values, R_.lon.values, lat0=38.0, lon0=127.0, k0=1.0, FE=200000, FN=600000)
pts = np.column_stack([bx, by])
inside = np.zeros(len(R_), bool)
for rec, shp in zip(recs, shapes):
    if not rec[cc].decode().strip().startswith("21"): continue
    cnt = np.zeros(len(R_), int)
    for ring in shp: cnt += MPath(ring).contains_points(pts)
    inside |= (cnt % 2 == 1)                     # 섬·구멍은 짝홀 규칙
R_["in_busan"] = inside
R_ = R_[R_.in_busan].reset_index(drop=True); R_["new_id"] = range(1, len(R_) + 1)
R_.to_csv(OUT / f"02b_교차로_갈래수_{TAG}.csv", index=False, encoding="utf-8-sig")
vc = R_.type.value_counts()
print(f"[{TAG}] 부산 안 교차로(교차로 아님 포함) {len(R_):,}"); print(vc.to_string())

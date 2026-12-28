# -*- coding: utf-8 -*-
"""
09b 신규 교차로(2,867곳) 주간 사고 배정 + 사고 지점 기준 조회 지점
사고 → 교차로 (12/2 연구 결정): TAAS 도로형태가 교차로(110·115·120)인 주간 사고를 하나도 빠짐없이
  가장 가까운 OSM 교차로(3갈래 이상 전체 17,260곳)에 배정 (거리 제한 없음, 이전 76.2m 제한 삭제)
  → 그 교차로가 대상이면 채택. 2016~2025, 도로형태 110·115·120, 주간(01)
사고 → 접근로: 교차로 중심→사고 방위와 가장 가까운 접근로(거리 제한 없음, 12/1 확정). a = 거리 × cos(방위차), T = max(a, 경계 B)
조회 지점 (08-09 규칙): 접근로 진입 차로 선을 따라 T−5m ~ T + 정지시거, 3m 간격 (이미 조회한 지점 제외)
"""
import csv, json, math
from pathlib import Path
from collections import defaultdict, Counter
BASE = Path(__file__).resolve().parents[1]; V2 = BASE.parent; RES = BASE / "3_결과"
R = 6371008.8
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def wc(p, rows):
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def adiff(a, b): v = abs(a - b) % 360; return min(v, 360 - v)
def brg(x, y): return math.degrees(math.atan2(x, y)) % 360
def xy(c, lat, lon): return (math.radians(lon - c[1]) * R * math.cos(math.radians(c[0])), math.radians(lat - c[0]) * R)
def ll(c, x, y): return (c[0] + math.degrees(y / R), c[1] + math.degrees(x / (R * math.cos(math.radians(c[0])))))
def nn_index(pts, cell=200.0):
    g = defaultdict(list)
    for i, (x, y) in enumerate(pts): g[(int(x // cell), int(y // cell))].append(i)
    def q(x, y):
        best = (1e18, -1); r = 0
        while True:
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    for i in g.get((int(x // cell) + dx, int(y // cell) + dy), []):
                        d = math.hypot(pts[i][0] - x, pts[i][1] - y)
                        if d < best[0]: best = (d, i)
            if best[1] >= 0 and best[0] <= r * cell: return best
            r += 1
            if r > 200: return best
    return q
t = [r for r in rc(V2 / "01_TAAS_원자료/3_결과/01_TAAS_부산_교차로사고_2016_2025_수집20261110.csv")
     if r["road_stle_code"] in ("110", "115", "120") and 2016 <= int(r["acdnt_year"]) <= 2025]
nodes = [n for n in rc(V2 / "05_TAAS 4지 교차로/1_입력/05_사고자료_부산_공식교차로노드.csv") if n["NODE_TYPE"] == "101"]   # 101 = 도로교차점
NP = [(float(n["node_x"]), float(n["node_y"])) for n in nodes]; qn = nn_index(NP)
O = [o for o in rc(V2 / "02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_tol10_th45.csv") if o["type"] != "교차로 아님"]
OP = [(float(o["x5179"]), float(o["y5179"])) for o in O]; qo = nn_index(OP)
MAXD = float("inf")   # 12/2: 거리 제한 없음 (모든 사고를 가장 가까운 교차로에)
D = json.load(open(RES / "09_GSV_01_접근로.json", encoding="utf-8")); items = {I["osm_id"]: I for I in D["items"]}
rows = []; c0 = Counter()
for r in t:
    if r["tmzon_div_1_code"] != "01": c0["① 야간"] += 1; continue   # 순서: 주간 → 가장 가까운 교차로 → 대상 교차로
    d2, j = qo(float(r["x_crdnt"]), float(r["y_crdnt"]))
    if j < 0: c0["② 좌표 이상"] += 1; continue
    if d2 > MAXD: c0["② 가장 가까운 교차로 76.2m 밖"] += 1; continue
    oid = int(O[j]["osm_id"]); d1 = d2; i = None
    if oid not in items: c0["③ 대상 아님"] += 1; continue
    I = items[oid]; c = (I["lat"], I["lon"]); p = xy(c, float(r["LAT_WGS84"]), float(r["LON_WGS84"]))
    dist = math.hypot(*p); b = brg(*p)
    l = min(I["legs"], key=lambda l: adiff(l["leg_bearing"], b)); df = adiff(l["leg_bearing"], b)
    a = dist * math.cos(math.radians(df)); T = max(a, l["B"])
    epdo = int(r["dprs_cnt"]) + 0.1168 * int(r["sep_cnt"]) + 0.0068 * int(r["slp_cnt"]) + 0.0033 * int(r["inj_aplcnt_cnt"])
    rows.append(dict(acdnt_no=r["acdnt_no"], acdnt_year=r["acdnt_year"], osm_id=oid, leg_id=l["leg_id"], 사고_교차로거리_m=round(d2, 1), 중심거리_m=round(dist, 1), 방위차=round(df, 1), a_m=round(a, 1),
                     경계_m=l["B"], T_m=round(T, 1), 정지시거_m=l["W"], road_stle_code=r["road_stle_code"], acdnt_hdc=r["acdnt_hdc"],
                     dprs_cnt=r["dprs_cnt"], sep_cnt=r["sep_cnt"], slp_cnt=r["slp_cnt"], inj_aplcnt_cnt=r["inj_aplcnt_cnt"], EPDO_TAAS=round(epdo, 4),
                     LAT_WGS84=r["LAT_WGS84"], LON_WGS84=r["LON_WGS84"]))
wc(RES / "09_GSV_04_사고배정.csv", rows)
done = {q["q"] for q in rc(RES / "09_GSV_01_조회지점.csv")}; L = {l["leg_id"]: (I, l) for I in D["items"] for l in I["legs"]}
need = defaultdict(list)
for r in rows: need[r["leg_id"]].append((r["T_m"] - 5, r["T_m"] + r["정지시거_m"] + 3))
q2 = []
for lid, iv in need.items():
    I, l = L[lid]; c = (I["lat"], I["lon"]); P = [xy(c, a, b) for a, b in l["appr"]]; acc = []
    for p0, p1 in zip(P, P[1:]):
        n = max(1, int(math.dist(p0, p1) // 1))
        for k in range(n): acc.append((p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n))
    last = -1e9
    for p in acc:
        d = math.hypot(*p)
        if any(lo <= d <= hi for lo, hi in iv) and d - last >= 3.0:
            la, lo_ = ll(c, *p); k_ = f"{la:.6f},{lo_:.6f}"; last = d
            if k_ not in done: q2.append(dict(leg_id=lid, q=k_))
wc(RES / "09_GSV_04_사고조회지점.csv", q2)
nl = len({r["leg_id"] for r in rows}); tot = sum(len(I["legs"]) for I in D["items"])
print(f"교차로 사고(110·115·120) {len(t):,} → 대상 교차로 주간 사고 {len(rows):,}건 | 제외 {dict(c0)}")
print(f"사고 접근로 {nl:,} / 전체 {tot:,} (사고 0건 {tot - nl:,}) | 추가 조회 지점 {len(q2):,} (고유 {len({q['q'] for q in q2}):,})")

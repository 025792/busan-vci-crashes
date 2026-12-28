# -*- coding: utf-8 -*-
"""
10b 방법 1 사고 배정 (09b와 같은 규칙, 대상 = 코드 4지 5,415곳)
09b 신규 교차로(2,867곳) 주간 사고 배정 + 사고 지점 기준 조회 지점
사고 → 교차로 (12/2 연구 결정): TAAS 도로형태가 교차로(110·115·120)인 주간 사고를 하나도 빠짐없이
  가장 가까운 OSM 교차로(3갈래 이상 전체 17,260곳)에 배정 (거리 제한 없음, 이전 76.2m 제한 삭제)
  → 그 교차로가 대상이면 채택. 2016~2025, 도로형태 110·115·120, 주간(01)
사고 → 접근로 (12/2 16시 변경; 근거: 사고를 가장 가까운 도로 구간에 배정 — Yue, 2025, A-9 "projected each crash onto its nearest street segment";
  Hu et al., 2024, B-14 "assigned to the nearest street link"): 사고 지점에서 가장 가까운 접근로 도로선(분리도로는 상·하행 선 모두)에 배정(거리 제한 없음).
  이전 규칙(교차로 중심→사고 방위와 가장 가까운 접근로)은 경계 근처에서 도로와 어긋나 폐기. a = 교차로 중심 → 도로선 위 가장 가까운 점 거리, T = max(a, 경계 B)
조회 지점 (08-09 규칙): 접근로 진입 차로 선을 따라 T−5m ~ T + 정지시거, 3m 간격 (이미 조회한 지점 제외)
"""
import csv, json, math, sys
from pathlib import Path
from collections import defaultdict, Counter
BASE = Path(__file__).resolve().parents[1]; V2 = BASE.parent; RES = BASE / "3_결과"   # 10 방법 1
R = 6371008.8
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def wc(p, rows):
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def adiff(a, b): v = abs(a - b) % 360; return min(v, 360 - v)
def brg(x, y): return math.degrees(math.atan2(x, y)) % 360
def xy(c, lat, lon): return (math.radians(lon - c[1]) * R * math.cos(math.radians(c[0])), math.radians(lat - c[0]) * R)
def ll(c, x, y): return (c[0] + math.degrees(y / R), c[1] + math.degrees(x / (R * math.cos(math.radians(c[0])))))
def near_line(p, P):   # 점 p에서 꺾은선 P까지 (거리, 가장 가까운 점)
    best = (1e18, None)
    for a, b in zip(P, P[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2)); qx, qy = a[0] + t * dx, a[1] + t * dy
        d = math.hypot(p[0] - qx, p[1] - qy)
        if d < best[0]: best = (d, (qx, qy))
    return best
def side_of(p, Ls):   # 선(교차로 → 바깥 방향)의 왼쪽 > 0 = 교차로를 바라볼 때 오른쪽(진입 차로 쪽). 선이 여러 개(분리도로)면 평균 = 가운데 선 기준
    sd = []
    for P in Ls:
        bst = None
        for a, b in zip(P, P[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
            t = 0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2)); d = math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
            if bst is None or d < bst[0]: bst = (d, a, b)
        if bst is None: continue
        _, a, b = bst
        if math.hypot(*a) > math.hypot(*b): a, b = b, a
        Lg = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0; sd.append(((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / Lg)
    return sum(sd) / len(sd) if sd else 0.0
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
D = json.load(open(RES / "10_M1_01_접근로.json", encoding="utf-8")); items = {I["osm_id"]: I for I in D["items"]}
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
    dl, q, l = min(((*near_line(p, [xy(c, *v) for v in ln]), l) for l in I["legs"] for ln in l["lines"] if len(ln) > 1), key=lambda z: z[0])
    # 12/2 연구 결정: 가장 가까운 접근로 선 기준 오른쪽(교차로를 바라볼 때, 우측통행의 진입 차로 쪽) 사고는 그 접근로,
    #   왼쪽 사고는 그 선의 왼쪽에 있는 이웃 접근로(교차로를 바라볼 때 왼쪽 = 방위가 시계 방향으로 다음인 접근로)에 귀속
    sd_ = side_of(p, [[xy(c, *v) for v in ln] for ln in l["lines"] if len(ln) > 1])
    lr = "오른쪽" if sd_ > 0 else "왼쪽"
    if lr == "왼쪽" and len(I["legs"]) > 1:
        lg = sorted(I["legs"], key=lambda o: o["leg_bearing"]); k_ = next(i for i, o in enumerate(lg) if o["leg_id"] == l["leg_id"])
        l = lg[(k_ + 1) % len(lg)]
        dl, q = min((near_line(p, [xy(c, *v) for v in ln]) for ln in l["lines"] if len(ln) > 1), key=lambda z: z[0])
    df = adiff(l["leg_bearing"], b); a = math.hypot(*q); T = max(a, l["B"])
    epdo = int(r["dprs_cnt"]) + 0.1168 * int(r["sep_cnt"]) + 0.0068 * int(r["slp_cnt"]) + 0.0033 * int(r["inj_aplcnt_cnt"])
    rows.append(dict(acdnt_no=r["acdnt_no"], acdnt_year=r["acdnt_year"], osm_id=oid, leg_id=l["leg_id"], 사고_교차로거리_m=round(d2, 1), 중심거리_m=round(dist, 1), 방위차=round(df, 1), 도로선거리_m=round(dl, 1), 선기준=lr, a_m=round(a, 1),
                     경계_m=l["B"], T_m=round(T, 1), 정지시거_m=l["W"], road_stle_code=r["road_stle_code"], acdnt_hdc=r["acdnt_hdc"],
                     dprs_cnt=r["dprs_cnt"], sep_cnt=r["sep_cnt"], slp_cnt=r["slp_cnt"], inj_aplcnt_cnt=r["inj_aplcnt_cnt"], EPDO_TAAS=round(epdo, 4),
                     LAT_WGS84=r["LAT_WGS84"], LON_WGS84=r["LON_WGS84"]))
OUT4 = RES / ("10_M1_04_사고배정_시험.csv" if "--dry" in sys.argv else "10_M1_04_사고배정.csv"); wc(OUT4, rows)
if "--dry" in sys.argv: print("시험 실행: 사고배정만", OUT4.name); raise SystemExit
done = {q["q"] for q in rc(RES / "10_M1_01_조회지점.csv")}; L = {l["leg_id"]: (I, l) for I in D["items"] for l in I["legs"]}
need = defaultdict(list)
for r in rows: need[r["leg_id"]].append((r["T_m"] - 5, r["T_m"] + r["정지시거_m"] + 3))
q2 = []
for lid, iv in need.items():
    I, l = L[lid]; c = (I["lat"], I["lon"]); P = [xy(c, a, b) for a, b in l["link"]]; acc = []
    for p0, p1 in zip(P, P[1:]):
        n = max(1, int(math.dist(p0, p1) // 1))
        for k in range(n): acc.append((p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n))
    last = -1e9
    for p in acc:
        d = math.hypot(*p)
        if any(lo <= d <= hi for lo, hi in iv) and d - last >= 5.0:
            la, lo_ = ll(c, *p); k_ = f"{la:.6f},{lo_:.6f}"; last = d
            if k_ not in done: q2.append(dict(leg_id=lid, q=k_))
wc(RES / "10_M1_04_사고조회지점.csv", q2)
nl = len({r["leg_id"] for r in rows}); tot = sum(len(I["legs"]) for I in D["items"])
print(f"교차로 사고(110·115·120) {len(t):,} → 대상 교차로 주간 사고 {len(rows):,}건 | 제외 {dict(c0)}")
print(f"사고 접근로 {nl:,} / 전체 {tot:,} (사고 0건 {tot - nl:,}) | 추가 조회 지점 {len(q2):,} (고유 {len({q['q'] for q in q2}):,})")

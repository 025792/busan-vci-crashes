# -*- coding: utf-8 -*-
"""
10 방법 1 (12/2): 표준노드링크·육안 검수 없이 OSM 4지(갈래 수 = 4, MIRE 2.0) 5,415곳 전체
  - 접근로: 갈래 1개 = 접근로 1개, 진출 전용 포함
  - 기준점 B: 모든 접근로 교차로 중심(0m) (12/2 확정, 연구 결정 '사고 0건은 교차로 기준')
  - 사진: 기준점(사고 0건 = B, 사고 = 사고 지점 T = max(a, B))에서 상류로 가장 가까운 1장, 거리 제한 없음
          이 갈래 방향(방위가 가장 가까운 갈래, 사고 배정과 같은 원칙), 분리도로는 들어가는 쪽만, 단일 도로는 들어가는 쪽 우선(도로교통법 제13조)
  - 폭·제한속도 기반 범위(반폭+14.5m, 정지시거)는 쓰지 않음. 조회 범위 = 접근로 링크 끝(다음 교차 노드, 구축기준 5.2.2 가, L-5)
  - 12/2 14시 변경(근거 없는 규칙 교체):
      ④ 메타데이터 조회 반경 10m → 50m: Street View API 기본값(W-1). 조회 간격 5m: 거리뷰 촬영 간격 5~20m(Cai et al., 2022, A-8 p.3)
         반경 10m로 OK였던 지점은 50m에서도 같은 파노라마(가장 가까운 것)라 그대로 쓰고, ZERO_RESULTS만 50m로 다시 조회
      ⑦ 카메라 방향 = 파노라마에서 가장 가까운 도로선 구간의 방향(교차로 쪽)(Cai et al., 2022, A-8, 원문 대조 필요)
         60° 넘게 어긋나면 접근로 방위로 바꾸던 예외는 근거가 없어 삭제(12/2 연구 결정 A안: 기존 영상 재사용 유지)
  - 영상은 09_GSV_신규교차로/3_결과/09_GSV_영상에 함께 저장(같은 사진은 다시 받지 않음)
"""
"""
[원본 09 설명 — 아래 10 설명이 우선]
09 신규 교차로(02d OSM 재추출) 접근로 GSV 영상 수집 — 11/27 확정 규칙(접근로당 1장)
대상: 02e 육안 검수 대상 2,867곳(OSM 4지·5지 이상, 표준노드 50m 대응, 기존 549곳과 안 겹침)
규칙(07-14·07-20과 같음)
  - 접근로: 02d 위상 병합 교차로의 갈래(연결로 제외, 분리도로 상·하행 1갈래). 접근로 선 = 교차로로 들어오는 차로(분리도로는 진입 쪽)
  - 표준노드링크 대응: 교차로 50m 대응 노드 + 중심 30m 안 표준노드를 한 교차로로 보고, 진입 링크(T_NODE = 교차로 노드) 중
    방향 차 30° 이내 → LANES·MAX_SPD (미대응: OSM 차로·정지시거 60m)
  - 경계 B: 횡단보도 중심 + 2.0m + 2.0m(경찰청 매뉴얼), 횡단보도는 교차도로 가장자리 밖 ~ 중앙값 + 3 MAD(Leys et al., 2019), 옆 ≤ 접근로 반폭 + 6m
            횡단보도 없음 → 교차도로 반폭 + 14.64m · 횡단보도 상한 65.4m (469곳에서 정한 값, 원고 3.3.3)
  - 교차도로 폭 = LANES × 2 × 차로폭(도로구조규칙 제10조 도시지역 최소: 70km/h 이상 3.25, 미만 3.00), 미대응 OSM
  - 접근로 반폭 = LANES × 차로폭 + 오른쪽 길어깨(제12조: 60km/h 이상 1.00, 미만 0.75) + 6m(07_GSV_19 OSM 위치 차이)
  - 정지시거 W = 도로구조규칙 제24조 표(MAX_SPD), 미대응 60m(50km/h)
  - 후보 파노라마: Google 촬영 2016~2025, 기존 육안 NG 제외, 이 갈래 쪽, 접근로 선 반폭 안, 다른 갈래 선보다 이 선에 가까움, 경계 B 상류
  - 선정(12/1 결정): 사고 0건 접근로 = 경계 B에서 상류로 가장 가까운 1장(0 ≤ s ≤ W)
                    사고 접근로 = 사고마다 사고 지점 기준 상류로 가장 가까운 1장(08·08-09 규칙: T = max(a, B), T ~ T+W, 없으면 T−5m ~ T 허용)
                    (09b_사고배정.py). 같은 파노라마·방향은 1장만 받고 여러 사고가 같이 씀
  - 카메라: 640×640, FOV 90, pitch 0, 도로 방향 정면(교차로 쪽)
실행
  VM/맥:  python3 09_GSV_수집.py prep       # 접근로·경계·조회 지점 (오프라인)
  맥:     python3 09_GSV_수집.py meta       # 메타데이터(무료), 이어받기
  VM/맥:  python3 09_GSV_수집.py select     # 선정 + 장수·비용
  맥:     python3 09_GSV_수집.py download --go [--max N]
"""
import csv, json, math, os, sys, threading, statistics as st, importlib.util, glob, unicodedata
from pathlib import Path
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
BASE = Path(__file__).resolve().parents[1]; V2 = BASE.parent; ROOT = V2.parent
RES = V2 / "09_GSV_신규교차로" / "3_결과"; M1 = BASE / "3_결과"; M1.mkdir(exist_ok=True)   # RES = 영상 저장 위치(09와 공유)
S02 = ROOT / "V1/010_GSV_4지재수집/스크립트/02_파노라마_선정_수집.py"
LEGS = M1 / "10_M1_01_접근로.json"; QF = M1 / "10_M1_01_조회지점.csv"
CACHE = M1 / "10_M1_02_메타데이터캐시.json"; ACC = M1 / "10_M1_04_사고배정.csv"; QF2 = M1 / "10_M1_04_사고조회지점.csv"; CACHE2 = M1 / "10_M1_04_사고메타데이터캐시.json"; SEL = M1 / os.environ.get("M1_SEL", "10_M1_03_선정.csv"); IMG = RES / "09_GSV_영상"
STAGE1_M = 30.0   # 2단계 조회의 1단계 폭(조회 순서일 뿐, 선정 결과에는 영향 없음)
STRICT = "--loose" not in sys.argv   # 12/2 20시: 대체 규칙(하류·나가는 쪽) 삭제. --loose 로 이전 방식
YMIN, YMAX, STEP, RADIUS = "2016", "2025", 5.0, 50   # 12/2: 반경 50m = API 기본값(W-1), 간격 5m = 촬영 간격 하한(A-8)
EXT = float(next((a.split("=")[1] for a in sys.argv if a.startswith("--ext=")), 60))   # 조회 범위(m)
SSD_T = {20: 20, 30: 30, 40: 45, 50: 60, 60: 80, 70: 100, 80: 120}
OSM_ERR, CW_HALF_W, STOP, K_MAD = 6.0, 2.0, 3.0, 3.0   # 12/2: STOP 2→3m (경찰청 편람 L-1: 정지선은 횡단보도로부터 3m 이상 전방 권장)
PHOTO_ERR = 14.5   # 12/1: 사진 선정 옆 범위 = 반폭 + 14.5m (OSM 도로선↔표준링크선 위치 차이 7,111개의 중앙값 5.58 + 3 MAD 2.97, Leys et al. 2019; 09e)
DEF_LANES = {"motorway": 6, "trunk": 6, "primary": 6, "secondary": 4, "tertiary": 2}
R = 6371008.8
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def wc(p, rows):
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def adiff(a, b): v = abs(a - b) % 360; return min(v, 360 - v)
def brg(x, y): return math.degrees(math.atan2(x, y)) % 360
def xy(c, lat, lon): return (math.radians(lon - c[1]) * R * math.cos(math.radians(c[0])), math.radians(lat - c[0]) * R)
def ll(c, x, y): return (c[0] + math.degrees(y / R), c[1] + math.degrees(x / (R * math.cos(math.radians(c[0])))))
def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = 0 if dx == dy == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
def line_dist(p, pts): return min(seg_dist(p, pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else 1e9
def lw(spd): return 3.25 if spd >= 70 else 3.00
def shoulder(spd): return 1.00 if spd >= 60 else 0.75
def ssd_of(spd): return float(SSD_T[max(20, min(80, int(spd))) // 10 * 10])

# ------------------------------------------------------------------ prep (오프라인)
def prep():
    src = (V2 / "02_OSM/2_스크립트/02d_OSM_교차로_위상병합.py").read_text(encoding="utf-8")
    src = src.replace('T = T[ins].reset_index(drop=True); T.insert(0, "osm_id", range(1, len(T) + 1)); T = T.drop(columns="key")',
                      'T = T[ins].reset_index(drop=True); T.insert(0, "osm_id", range(1, len(T) + 1))')
    src = src.replace('T.to_csv(OUT / f"02d_OSM_교차로_{TAG}.csv", index=False, encoding="utf-8-sig")', "")
    g = {"__file__": str(V2 / "02_OSM/2_스크립트/02d_OSM_교차로_위상병합.py"), "__name__": "x"}
    sys.argv = [sys.argv[0], "10", "45"]; exec(compile(src, "02d", "exec"), g)
    T, cl, nb, XY, LL, flow, ekind, deg, walk, D = (g[k] for k in ("T", "cl", "nb", "XY", "LL", "flow", "ekind", "deg", "walk", "D"))
    tags = {}
    for w in (e for e in D["elements"] if e["type"] == "way"):
        t = w.get("tags", {})
        for a, b in zip(w["nodes"][:-1], w["nodes"][1:]): tags[(a, b)] = t; tags[(b, a)] = t
    cross = [(e["lat"], e["lon"]) for e in D["elements"] if e["type"] == "node" and e.get("tags", {}).get("highway") == "crossing"]
    CN = {e["id"] for e in D["elements"] if e["type"] == "node" and e.get("tags", {}).get("highway") == "crossing"}
    NOT4 = ("사람:3지", "사람:5지 이상", "사람:입체·연결로", "사람:교차로 아님")
    NOT4 = NOT4 + ("기존 V1:4지 아님",)   # 12/1: 4지 아님으로 판정된 곳만 제외, 기존 V1 4지 포함, 미검수는 포함 후 나중에 육안 검수로 제외
    tgt = {int(r["osm_id"]): r for r in rc(V2 / "02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_tol10_th45.csv") if r["type"] == "4지"}   # 방법 1: 코드 4지 전체
    T = T[T.osm_id.isin(tgt)]
    # 표준노드링크
    M03 = {int(r["osm_id"]): r for r in rc(V2 / "03_표준노드링크/3_결과/03e_OSM교차로_표준노드_1대1_tol10_th45_13.4m.csv")}
    links = rc(V2 / "03_표준노드링크/3_결과/03d_표준링크_부산.csv")
    nodes = {r["NODE_ID"]: (float(r["x"]), float(r["y"])) for r in rc(V2 / "03_표준노드링크/3_결과/03d_표준노드_부산.csv") if r["NODE_TYPE"] == "101"}
    allnodes = {r["NODE_ID"]: (float(r["x"]), float(r["y"])) for r in rc(V2 / "03_표준노드링크/3_결과/03d_표준노드_부산.csv")}
    lin = defaultdict(list)
    for r in links: lin[r["T_NODE"]].append(r)
    def tm_cb(lat, lon):   # 위경도 → 중부원점(표준노드 좌표계)
        s2 = (V2 / "02_OSM/2_스크립트/02b_교차로_갈래수_재분류.py").read_text(encoding="utf-8"); gg = {"math": math, "np": __import__("numpy")}
        exec(s2[s2.index("A_, F_"):s2.index("# ---------- 1)")], gg); return gg["tm"](lat, lon, lat0=38.0, lon0=127.0, k0=1.0, FE=200000, FN=600000)
    import numpy as np
    cbx, cby = tm_cb(T.lat.values, T.lon.values)
    ngrid = defaultdict(list)
    for nid, (x, y) in nodes.items(): ngrid[(int(x // 50), int(y // 50))].append(nid)
    def lanes_of(t):
        try: return max(int(x) for x in str(t.get("lanes", "")).replace(";", ",").split(",") if x.strip().isdigit())
        except ValueError: pass
        hw = t.get("highway", "").replace("_link", ""); n = DEF_LANES.get(hw, 2)
        return max(1, n // 2) if t.get("oneway") == "yes" else n
    def trace(a, b, maxlen=220.0):
        """a→b 방향으로 도로를 따라 maxlen m까지(차수 2 통과, 교차점은 직진 성분 45° 이내로 계속)"""
        pts = [a, b]; L = math.dist(XY[a], XY[b])
        while L < maxlen:
            cur, prev = pts[-1], pts[-2]; nx = [k for k in nb[cur] if k != prev]
            if not nx: break
            h0 = brg(XY[cur][0] - XY[prev][0], XY[cur][1] - XY[prev][1])
            nxt = min(nx, key=lambda k: adiff(brg(XY[k][0] - XY[cur][0], XY[k][1] - XY[cur][1]), h0))
            if adiff(brg(XY[nxt][0] - XY[cur][0], XY[nxt][1] - XY[cur][1]), h0) > 45 or nxt in pts: break
            L += math.dist(XY[cur], XY[nxt]); pts.append(nxt)
        return pts
    out = []; qrows = []
    for (_, r), bx_, by_ in zip(T.iterrows(), cbx, cby):
        mem = set(cl[r.key]); c = (float(r.lat), float(r.lon)); C0 = (np.mean([XY[n][0] for n in mem]), np.mean([XY[n][1] for n in mem]))
        arms = []
        for a in mem:
            for b in nb[a]:
                p = walk(a, b)
                if p[-1] in mem or ekind.get((a, b)) == "link": continue
                if tags.get((a, b), {}).get("highway") == "busway": continue   # 12/5 규칙 보강 R1: 버스 전용로는 갈래 아님(02d와 같음)
                q = p[-1]   # 교차로와 다음 노드를 잇는 방위 (OSMnx 간선 방위, 12/1)
                arms.append(dict(a=a, b=b, brg=brg(XY[q][0] - C0[0], XY[q][1] - C0[1]), flow={"f": "out", "b": "in", "t": "two"}[flow[(a, b)]], t=tags.get((a, b), {}), key=p[-1]))
        uniq = {}
        for m_ in arms: uniq.setdefault(m_["key"], m_)   # 12/2: 02d와 같은 기준(다음 교차 노드가 같으면 한 갈래)
        arms = list(uniq.values()); pairs = []
        for i in range(len(arms)):
            for j in range(i + 1, len(arms)):
                if {arms[i]["flow"], arms[j]["flow"]} == {"in", "out"}:
                    d = adiff(arms[i]["brg"], arms[j]["brg"])
                    if d <= 45: pairs.append((d, i, j))
        used, groups = set(), []
        for d, i, j in sorted(pairs):
            if i in used or j in used: continue
            used |= {i, j}; groups.append([i, j])
        groups += [[i] for i in range(len(arms)) if i not in used]
        import cmath   # 12/5 규칙 보강 R2: 방향 차 10° 미만 갈래는 한 갈래(02d와 같음)
        def _cm(gr): return math.degrees(cmath.phase(sum(cmath.rect(1, math.radians(arms[k]["brg"])) for k in gr))) % 360
        while True:
            best = None
            for i_ in range(len(groups)):
                for j_ in range(i_ + 1, len(groups)):
                    d_ = adiff(_cm(groups[i_]), _cm(groups[j_]))
                    if d_ < 10 and (best is None or d_ < best[0]): best = (d_, i_, j_)
            if best is None: break
            groups[best[1]] += groups[best[2]]; del groups[best[2]]
        # 표준노드: 대응 노드 + 중심 30m 안 노드
        inn = set()   # 방법 1: 표준노드링크 안 씀
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for nid in ngrid.get((int(bx_ // 50) + dx, int(by_ // 50) + dy), []):
                    pass   # 13.4m: 03e와 같은 기준(Leys et al., 2019)
        inlinks = [lk for n_ in inn for lk in lin[n_] if lk["F_NODE"] not in inn and lk["F_NODE"] in allnodes]
        legs = []
        for k, gidx in enumerate(groups):
            G_ = [arms[i] for i in gidx]
            appr = next((m_ for m_ in G_ if m_["flow"] == "in"), None) or next((m_ for m_ in G_ if m_["flow"] == "two"), None) or G_[0]
            lb = appr["brg"] if len(G_) == 1 else (lambda v: brg(sum(math.sin(math.radians(m_["brg"])) for m_ in G_), sum(math.cos(math.radians(m_["brg"])) for m_ in G_)))(0)
            lines = []
            for m_ in G_:
                pts = trace(m_["a"], m_["b"]); lines.append([[round(LL[n][0], 7), round(LL[n][1], 7)] for n in pts])
            tp = trace(appr["a"], appr["b"]); ap = [[round(LL[n][0], 7), round(LL[n][1], 7)] for n in tp]
            wp = walk(appr["a"], appr["b"]); lk_ = [[round(LL[n][0], 7), round(LL[n][1], 7)] for n in wp]   # 12/2: 사진 찾는 범위 = 접근로 링크(다음 교차 노드까지, 구축기준 5.2.2 가 L-5)
            lk_len = sum(math.dist(XY[u], XY[v]) for u, v in zip(wp, wp[1:]))
            cw_d = None   # 접근로 선에서 처음 만나는 횡단보도(다음 교차점 전까지)
            for n_ in tp[1:]:
                if n_ in mem: continue
                if n_ in CN: cw_d = math.dist(XY[n_], C0); break
                if len(nb[n_]) >= 3: break
            best = None   # 1:1 대응은 교차로 단위로 아래에서 다시 정함
            lanes_osm = sum(lanes_of(m_["t"]) for m_ in G_) if len(G_) > 1 else lanes_of(appr["t"])
            osm_w = lanes_osm * 3.25 + (2.0 if len(G_) == 2 else 0)
            row = dict(leg_id=f"{int(r.osm_id)}_{k}", osm_id=int(r.osm_id), lat=c[0], lon=c[1], leg_bearing=round(lb, 1), n_carriage=len(G_),
                       highway=appr["t"].get("highway", ""), osm_w=round(osm_w, 2), link_id=best[1]["LINK_ID"] if best else "",
                       LANES=best[1]["LANES"] if best else "", MAX_SPD=best[1]["MAX_SPD"] if best else "", link_ang=round(best[0], 1) if best else "",
                       lines=lines, appr=ap, link=lk_, link_len=round(lk_len, 1), cw_d=None if cw_d is None else round(cw_d, 2))
            legs.append(row)
        # 접근로 ↔ 진입 링크 1:1: 방향 차가 작은 쌍부터 (구축기준: 링크 = 교차로 사이 방향별 구간)
        pr = []
        for li, row in enumerate(legs):
            for lk in inlinks:
                tn = allnodes[lk["T_NODE"]]; fn = allnodes[lk["F_NODE"]]; lbk = brg(fn[0] - tn[0], fn[1] - tn[1])
                # 링크 방향에서 가장 가까운 접근로가 이 접근로일 때만 (사고 → 가장 가까운 접근로 배정과 같은 원칙)
                if min(range(len(legs)), key=lambda q: adiff(lbk, legs[q]["leg_bearing"])) != li: continue
                pr.append((adiff(lbk, row["leg_bearing"]), li, lk["LINK_ID"], lk))
        ul, uk = set(), set()
        for d_, li, kid, lk in sorted(pr, key=lambda x: x[0]):
            if li in ul or kid in uk: continue
            ul.add(li); uk.add(kid); legs[li].update(link_id=lk["LINK_ID"], LANES=lk["LANES"], MAX_SPD=lk["MAX_SPD"], link_ang=round(d_, 1))
        out.append(dict(osm_id=int(r.osm_id), lat=c[0], lon=c[1], legs=legs))
    # 경계 B
    cg = defaultdict(list)
    for la, lo in cross: cg[(round(la * 500), round(lo * 500))].append((la, lo))
    def near(c):
        k = (round(c[0] * 500), round(c[1] * 500)); return [p for dx in (-1, 0, 1) for dy in (-1, 0, 1) for p in cg.get((k[0] + dx, k[1] + dy), [])]
    def ok(l): return l["LANES"] not in ("", "0") and l["MAX_SPD"] not in ("", "0")
    def full_w(l): return int(float(l["LANES"])) * 2 * lw(int(float(l["MAX_SPD"]))) if ok(l) else l["osm_w"]
    def half_app(l):
        if ok(l): s = int(float(l["MAX_SPD"])); return int(float(l["LANES"])) * lw(s) + shoulder(s) + OSM_ERR
        return l["osm_w"] / 2 + 0.75 + OSM_ERR
    def geom(I, l):
        u = (math.sin(math.radians(l["leg_bearing"])), math.cos(math.radians(l["leg_bearing"])))
        others = [o for o in I["legs"] if o["leg_id"] != l["leg_id"]]
        crossing = [o for o in others if 45 <= adiff(o["leg_bearing"], l["leg_bearing"]) <= 135] or others
        half = max([full_w(o) / 2 for o in crossing] or [0]); hA = half_app(l)
        c = (I["lat"], I["lon"])
        cw = [x * u[0] + y * u[1] for x, y in (xy(c, la, lo) for la, lo in near(c)) if x * u[0] + y * u[1] >= half and abs(-x * u[1] + y * u[0]) <= hA]
        return half, hA, cw
    # 경계 상수는 469곳에서 정한 값을 그대로 씀(원고 3.3.3): 횡단보도 탐색 상한 중앙값+3MAD = 65.4m, 횡단보도 없을 때 가산값 14.64m
    fence, MARGIN = 65.4, 14.64
    print(f"횡단보도 상한 {fence}m, MARGIN {MARGIN}m (469곳 기준 값)")
    for I in out:
        for l in I["legs"]:
            l["B"], l["B_src"] = 0.0, "교차로 중심"   # 12/2 확정: 모든 접근로 교차로 중심 기준(OSM 횡단보도는 4.5%만 있고 도로 중간 횡단보도를 거를 근거가 없음)
            l["hA"] = ""; l["W"] = l["link_len"]   # 12/2: 60m(근거 없음) → 접근로 링크 끝까지
            # 조회 지점: 진입 차로 선을 따라 B ~ B+W, 3m 간격 (선 위 거리 = 중심에서의 직선거리 기준)
            c = (I["lat"], I["lon"]); P = [xy(c, a, b) for a, b in l["link"]]; acc = []
            for p0, p1 in zip(P, P[1:]):
                n = max(1, int(math.dist(p0, p1) // 1))
                for t in range(n): acc.append((p0[0] + (p1[0] - p0[0]) * t / n, p0[1] + (p1[1] - p0[1]) * t / n))
            last = -1e9
            for p in acc:
                d = math.hypot(*p)
                if l["B"] - 3 <= d <= l["B"] + l["W"] + 3 and d - last >= STEP:
                    la, lo = ll(c, *p); qrows.append(dict(leg_id=l["leg_id"], q=f"{la:.6f},{lo:.6f}")); last = d
    json.dump(dict(fence=fence, MARGIN=MARGIN, items=out), open(LEGS, "w", encoding="utf-8"), ensure_ascii=False)
    wc(QF, qrows)
    nl = sum(len(I["legs"]) for I in out); nm = sum(1 for I in out for l in I["legs"] if ok(l))
    print(f"교차로 {len(out):,} · 접근로 {nl:,} (표준링크 대응 {nm:,}) · 조회 지점 {len(qrows):,} (고유 {len({q['q'] for q in qrows}):,})")

# ------------------------------------------------------------------ meta (맥, 무료)
def s02():
    spec = importlib.util.spec_from_file_location("s02", S02); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def meta():
    global CACHE, QF
    if "--acc" in sys.argv: CACHE, QF = CACHE2, QF2
    m = s02(); cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}; lock = threading.Lock()
    def save():
        with lock: snap = dict(cache)
        tmp = CACHE.with_suffix(".tmp"); json.dump(snap, open(tmp, "w", encoding="utf-8")); os.replace(tmp, CACHE)
    # 12/2: 반경 50m로 바꿈 → OK는 그대로(반경 안 가장 가까운 파노라마는 같음), ZERO_RESULTS·NOT_FOUND는 50m 결과(_r=50)가 없으면 다시 조회
    todo = sorted({r["q"] for r in rc(QF)} - {k for k, v in cache.items() if v.get("status") == "OK" or (v.get("status") in ("ZERO_RESULTS", "NOT_FOUND") and v.get("_r") == RADIUS)})
    # 12/2 2단계 조회(결과는 링크 전체 조회와 같음): stage1 = 기준점에서 STAGE1_M 안, stage2 = stage1 선정에서 상류 사진을 못 찾은 기준점만 그 너머 링크 끝까지
    stg = "1" if "--stage1" in sys.argv else ("2" if "--stage2" in sys.argv else "")
    if stg:
        D_ = json.load(open(LEGS, encoding="utf-8")); CC = {l["leg_id"]: (I["lat"], I["lon"]) for I in D_["items"] for l in I["legs"]}
        if CACHE == CACHE2:   # 사고 기준점 T
            bases = defaultdict(list)
            for r in rc(ACC): bases[r["leg_id"]].append((r["acdnt_no"], float(r["T_m"])))
        else:
            bases = {lid: [("", 0.0)] for lid in CC}
        lo_ = {}
        if stg == "2":
            need = set()
            for r in rc(SEL):
                if ((r["기준"] == "사고") == (CACHE == CACHE2)) and (r["상태"] != "선정" or not (0 <= float(r["기준에서_m"] or -1) <= STAGE1_M)):
                    need.add((r["leg_id"], r.get("acdnt_no", "")))
        qrow = defaultdict(set)
        for r in rc(QF): qrow[r["q"]].add(r["leg_id"])
        keep = []
        for k in todo:
            la_, lo2 = map(float, k.split(","))
            for lid in qrow.get(k, ()):
                if lid not in CC: continue
                d = math.hypot(*xy(CC[lid], la_, lo2))
                hit = False
                for an, T in bases.get(lid, []):
                    if stg == "1" and T - 5 - 3 <= d <= T + STAGE1_M + 3: hit = True
                    if stg == "2" and (lid, an if CACHE == CACHE2 else "") in need and d > T + STAGE1_M: hit = True
                if hit: keep.append(k); break
        print(f"{stg}단계: 전체 남은 {len(todo):,}건 중 {len(keep):,}건 조회", flush=True); todo = keep
        if "--dry" in sys.argv: return
    print(f"메타데이터 조회 {len(todo):,}건 (캐시 {len(cache):,}건)", flush=True)
    if todo:
        j0 = m.get(m.META_URL, {"location": todo[0], "radius": RADIUS, "source": "outdoor", "key": m.API_KEY})
        if j0.get("status") in ("REQUEST_DENIED", "OVER_QUERY_LIMIT", "INVALID_REQUEST"): sys.exit(f"API 거부: {j0.get('status')}")
    def one(k):
        j = m.get(m.META_URL, {"location": k, "radius": RADIUS, "source": "outdoor", "key": m.API_KEY})
        if isinstance(j, dict): j["_r"] = RADIUS
        with lock: cache[k] = j
    n = 0
    with ThreadPoolExecutor(int(os.environ.get("META_WORKERS", getattr(m, "WORKERS", 16)))) as ex:
        for _ in ex.map(one, todo):
            n += 1
            if n % 2000 == 0: print(f"   {n:,}/{len(todo):,}", flush=True); save()
    save(); print("메타데이터 완료", flush=True)

# ------------------------------------------------------------------ select
def ng_panos():
    ex = set()
    for p in glob.glob(str(V2 / "0[78]_GSV*/**/*판정*.csv"), recursive=True) + glob.glob(str(V2 / "0[78]_GSV*/1_입력/*NG*.csv")):
        try: rows = rc(p)
        except Exception: continue
        for r in rows:
            if str(r.get("판정", "")).startswith("NG"):
                pid = r.get("pano_id") or (r.get("image", "").split("/")[-1].split("_")[-2] if r.get("image") else "")
                if pid and len(pid) > 8: ex.add(pid)
    return ex
def select():
    D = json.load(open(LEGS, encoding="utf-8")); cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}
    for p_ in [CACHE2, RES / "09_GSV_02_메타데이터캐시.json", RES / "09_GSV_04_사고메타데이터캐시.json"]:
        if p_.exists():
            for k, j in json.load(open(p_, encoding="utf-8")).items(): cache.setdefault(k, j)
    ACCS = defaultdict(list)
    if ACC.exists():
        for a in rc(ACC): ACCS[a["leg_id"]].append(a)
    for p in [V2 / "07_GSV_접근로_2016_2025/1_입력/07_GSV_메타데이터캐시_V1.json"] + sorted((V2 / "07_GSV_접근로_2016_2025/3_결과").glob("*메타데이터캐시*.json")) + sorted((V2 / "08_GSV_사고지점_정면/3_결과").glob("*메타데이터캐시*.json")):
        if p.exists():
            for k, j in json.load(open(p, encoding="utf-8")).items(): cache.setdefault("_" + k, j)
    EX = ng_panos(); pool = {}
    for j in cache.values():
        if j.get("status") == "OK" and j.get("pano_id") not in EX: pool[j["pano_id"]] = j
    pg = defaultdict(list)
    for j in pool.values(): pg[(round(j["location"]["lat"] * 500), round(j["location"]["lng"] * 500))].append(j)
    # 12/1 수정 ① (12/2 취소) 진출 전용 접근로 제외 → 포함으로 변경 (MIRE 2.0 항목 133: 일방통행 접근로도 접근로)
    #           ② 우측통행(도로교통법 제13조 제3항): 들어가는 쪽 차로(교차로를 바라볼 때 도로 오른쪽)의 파노라마만 선정
    #              분리도로(n_carriage=2)는 들어가는 쪽만, 단일 도로는 들어가는 쪽 우선(없으면 나머지) → 육안 재검수
    #           ③ 1차 검수에서 '방향 다름'으로 판정된 (교차로, 파노라마)는 후보에서 제외
    BR = {r["osm_id"]: r["brgs"] for r in rc(V2 / "02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_tol10_th45.csv")}
    def flow(l):
        ent = [(float(t[:-1]), t[-1]) for t in BR.get(str(l["osm_id"]), "").split(";") if t]
        near_ = {f for a, f in ent if adiff(a, l["leg_bearing"]) <= 45}
        if not near_ or "t" in near_ or near_ == {"i", "o"}: return "양방향"
        return "진출 전용" if near_ == {"o"} else "진입 전용"
    JF = RES / "09_GSV_06_사진검수_판정.csv"; WRONG = set()
    for JF in [JF, RES / "09_GSV_07_저VCI_재검수.csv", RES / "09_GSV_08_재선정_검수_판정.csv"]:   # 12/2: 08 판정의 방향 다름도 후보에서 뺌
        if not JF.exists(): continue
        for r in rc(JF):
            if r["판정"] == "방향 다름":
                st = Path(r["image"]).stem.split("_"); WRONG.add((st[0], "_".join(st[1:-1])))
    rows = []
    for I in D["items"]:
        c = (I["lat"], I["lon"]); k = (round(c[0] * 500), round(c[1] * 500))
        js = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in pg.get((k[0] + dx, k[1] + dy), [])]
        LX = {l["leg_id"]: [[xy(c, a, b) for a, b in ln] for ln in l["lines"]] for l in I["legs"]}
        for l in I["legs"]:
            lid, lb = l["leg_id"], l["leg_bearing"]; u = (math.sin(math.radians(lb)), math.cos(math.radians(lb)))
            others = [o for o in I["legs"] if o["leg_id"] != lid]; cands = {}
            for j in js:
                if "Google" not in j.get("copyright", "") or not (YMIN <= j.get("date", "")[:4] <= YMAX): continue
                p = xy(c, j["location"]["lat"], j["location"]["lng"]); bn = brg(*p)
                if others and min(adiff(bn, o["leg_bearing"]) for o in others) < adiff(bn, lb): continue
                al = p[0] * u[0] + p[1] * u[1]
                pass   # 12/2: 기준점 뒤 5m 제한(근거 없음) 삭제
                own = min(line_dist(p, ln) for ln in LX[lid]); oth = min([line_dist(p, ln) for o in others for ln in LX[o["leg_id"]]] or [1e9])
                pass   # 방법 1: 폭 기준·가장 가까운 선 기준 없음(방위 기준만)
                if (str(I["osm_id"]), j["pano_id"]) in WRONG: continue
                sd = []
                for ln in LX[lid]:
                    bst = None
                    for a, b in zip(ln, ln[1:]):
                        d = seg_dist(p, a, b)
                        if bst is None or d < bst[0]: bst = (d, a, b)
                    if bst is None: continue
                    _, a, b = bst
                    if math.hypot(*a) > math.hypot(*b): a, b = b, a
                    L_ = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
                    sd.append(((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / L_)
                side = sum(sd) / len(sd) if sd else 0.0   # > 0 = 들어가는 쪽(우측통행)
                if l.get("n_carriage", 1) >= 2 and side <= 0: continue
                cands[j["pano_id"]] = (al, p, j, side)
            base = dict(leg_id=lid, osm_id=I["osm_id"], leg_bearing=lb, LANES=l["LANES"], MAX_SPD=l["MAX_SPD"], 경계_m=round(l["B"], 2),
                        경계근거=l["B_src"], 정지시거_m=l["W"], 반폭_m=l["hA"])
            def head(p):   # 12/2 ⑦(A안): 가장 가까운 도로선 구간의 방향, 교차로 쪽(Cai et al., 2022, A-8). 60° 예외(근거 없음)는 삭제
                best = None
                for ln in LX[lid]:
                    for a, b in zip(ln, ln[1:]):
                        d = seg_dist(p, a, b)
                        if best is None or d < best[0]: best = (d, a, b)
                _, a, b = best
                if math.hypot(*b) > math.hypot(*a): a, b = b, a
                h = brg(b[0] - a[0], b[1] - a[1])
                return round(h, 1)
            def pick1(T0, W, C):
                up = [(al - T0, pid, p, j) for pid, (al, p, j, sd) in C.items() if 0 <= al - T0 <= W]
                if up: return min(up, key=lambda x: x[0])
                if STRICT: return None   # 12/2 연구 결정: 상류(교차로로 들어가는 방향)에 없으면 결측. 하류 사진 대체 삭제
                back = [(T0 - al, pid, p, j) for pid, (al, p, j, sd) in C.items() if 0 < T0 - al]   # (이전) 상류에 없으면 가장 가까운 사진
                return (lambda x: (-x[0],) + x[1:])(min(back, key=lambda x: x[0])) if back else None
            def pick(T0, W):
                r_ = pick1(T0, W, {k: v for k, v in cands.items() if v[3] > 0})   # 들어가는 쪽만 (도로교통법 제13조 제3항)
                if STRICT: return r_   # 12/2 연구 결정: 진입 차로가 아닌 사진(나가는 쪽 대체) 절대 사용 금지 → 없으면 결측
                return r_ if r_ is not None else pick1(T0, W, cands)
            def emit(extra, T0, kind):
                r = pick(T0, l["W"])
                if r is None: rows.append(dict(base, 기준=kind, **extra, 상태="후보 없음", pano_id="", date="", 기준에서_m="", heading="", pano_lat="", pano_lon="", image="")); return
                sv, pid, p, j = r; h = head(p)
                rows.append(dict(base, 기준=kind, **extra, 상태="선정", pano_id=pid, date=j.get("date", ""), 기준에서_m=round(sv, 1), heading=h,
                                 pano_lat=j["location"]["lat"], pano_lon=j["location"]["lng"], image=f"09_GSV_영상/{I['osm_id']}_{pid}_{int(round(h))}.jpg"))
            if False:   # 방법 1: 표준링크 없는 접근로도 포함
                for a in (ACCS.get(lid) or [dict(acdnt_no="", T_m=round(l["B"], 2))]):
                    rows.append(dict(base, 기준="사고" if a["acdnt_no"] else "정지선", acdnt_no=a["acdnt_no"], T_m=a["T_m"], 상태="표준링크 없음 제외",
                                     pano_id="", date="", 기준에서_m="", heading="", pano_lat="", pano_lon="", image=""))
                continue
            if False and flow(l) == "진출 전용":   # 12/2: 진출 전용도 포함 (MIRE 2.0 항목 133: 일방통행도 접근로)
                for a in (ACCS.get(lid) or [dict(acdnt_no="", T_m=round(l["B"], 2))]):
                    rows.append(dict(base, 기준="사고" if a["acdnt_no"] else "정지선", acdnt_no=a["acdnt_no"], T_m=a["T_m"], 상태="진출 전용 제외",
                                     pano_id="", date="", 기준에서_m="", heading="", pano_lat="", pano_lon="", image=""))
                continue
            if os.environ.get("CENTER_ALL") == "1":   # 12/2 민감도(측정 위치 통일): 사고 유무와 관계없이 모든 접근로를 교차로 중심 기준 사진으로
                emit(dict(acdnt_no="", T_m=round(l["B"], 2)), l["B"], "정지선"); continue
            if ACCS.get(lid):
                for a in ACCS[lid]: emit(dict(acdnt_no=a["acdnt_no"], T_m=a["T_m"]), float(a["T_m"]), "사고")
            else:
                emit(dict(acdnt_no="", T_m=round(l["B"], 2)), l["B"], "정지선")
    # 12/2: 이미 받은 영상 재사용 — 같은 파노라마·방향 차 1° 이하(파일 이름의 방향 정수 반올림 차이)
    idx = defaultdict(list)
    for p_ in glob.glob(str(V2 / "0[789]_*" / "**" / "*.jpg"), recursive=True):
        st_ = Path(p_).stem.split("_")
        try: idx["_".join(st_[1:-1])].append((float(st_[-1]), p_))
        except ValueError: pass
    reuse = 0
    for r_ in rows:
        if r_["상태"] != "선정" or (RES / r_["image"]).exists(): continue
        m_ = [p_ for h_, p_ in idx.get(r_["pano_id"], []) if adiff(h_, float(r_["heading"])) <= 1]
        if m_: r_["image"] = os.path.relpath(m_[0], RES); reuse += 1
    print(f"기존 영상 재사용 {reuse:,}행", flush=True)
    wc(SEL, rows); cnt = Counter((r["기준"], r["상태"]) for r in rows); imgs = {r["image"] for r in rows if r["상태"] == "선정"}; n = len(imgs)
    have = sum(1 for x in imgs if (RES / x).exists())
    print(f"선정 행 {len(rows):,}: {dict(cnt)} · 고유 영상 {n:,}장, 새로 받을 영상 {n - have:,}장 (받은 것 {have:,})", flush=True)
    print(f"비용: 12월 무료 10,000장 기준 초과 {max(0, n - have - 10000):,}장 × $7/1,000")

# ------------------------------------------------------------------ download (맥)
def download():
    if "--go" not in sys.argv: sys.exit("받으려면 --go")
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 10**9
    m = s02(); IMG.mkdir(exist_ok=True)
    seen = set(); todo = []
    for r in rc(SEL):
        if r["상태"] == "선정" and r["image"] not in seen and not (RES / r["image"]).exists(): seen.add(r["image"]); todo.append(r)
    todo = todo[:mx]
    print(f"영상 {len(todo):,}장 받기", flush=True); fail = []; lock = threading.Lock()
    SECRET = os.environ.get("GSV_URL_SECRET", "")   # 12/2: URL 서명(서명 요청은 하루 한도 없음). 비밀값은 환경 변수로만 읽음
    if SECRET: print("URL 서명 사용", flush=True)
    def signed_get(params):
        import hmac, hashlib, base64, urllib.parse, urllib.request
        q = urllib.parse.urlencode(params); path = urllib.parse.urlparse(m.IMG_URL).path + "?" + q
        sig = base64.urlsafe_b64encode(hmac.new(base64.urlsafe_b64decode(SECRET), path.encode(), hashlib.sha1).digest()).decode()
        try:
            with urllib.request.urlopen(m.IMG_URL + "?" + q + "&signature=" + sig, timeout=30) as resp: return resp.headers.get("Content-Type"), resp.read()
        except Exception: return None, None
    def one(r):
        prm = {"size": "640x640", "pano": r["pano_id"], "heading": r["heading"], "fov": 90, "pitch": 0, "return_error_code": "true", "key": m.API_KEY}
        ct, body = signed_get(prm) if SECRET else m.get(m.IMG_URL, prm, binary=True)
        if ct and "image" in str(ct) and body: open(RES / r["image"], "wb").write(body)
        else:
            with lock: fail.append(r["leg_id"])
    n = 0
    with ThreadPoolExecutor(int(os.environ.get("DL_WORKERS", 32))) as ex:   # 12/2: 8 → 32 (속도)
        for _ in ex.map(one, todo):
            n += 1
            if n % 500 == 0: print(f"   {n:,}/{len(todo):,}", flush=True)
    print(f"완료 · 실패 {len(fail)}", flush=True)

if __name__ == "__main__":
    {"prep": prep, "meta": meta, "select": select, "download": download}[sys.argv[1]]()

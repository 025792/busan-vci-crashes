# -*- coding: utf-8 -*-
"""
4지 교차로 접근로별 '노드 직전' 거리뷰 수집  (맥 터미널에서 실행)
=====================================================================
규칙
 1) 접근로마다 노드에서 10~50m 떨어진 조회 지점(01_조회지점.csv)으로 메타데이터를 조회한다.
    (위치로 조회하면 그 지점의 가장 최신 파노라마가 돌아온다)
 2) 돌아온 파노라마 가운데 아래를 모두 만족하는 것만 후보로 둔다.
    - 노드까지 거리 10~50m
    - 노드에서 본 방위가 해당 접근로 방위와 ANG_TOL도 이내이고, 다른 접근로보다 이 접근로에 가장 가깝다
      (= 그 접근로 쪽에 있다 = 노드를 넘어가지 않았다)
    - Google 촬영 영상(이용자 업로드 사진 제외)
 3) 후보 가운데 노드에 가장 가까운 파노라마 = '노드를 넘어가기 직전' 지점으로 선정한다.
 4) 선정한 파노라마에서 노드를 바라보는 방향(heading = 파노라마→노드 방위)으로
    640x640, 화각 90°, 피치 0° 영상을 받는다. (기존 수집과 같은 크기·화각)
 5) 4개 접근로 모두 같은 규칙을 적용하고, 후보가 없는 접근로는 '파노라마 없음'으로 기록한다.

실행
  cd ~/dev/졸업논문/010_GSV_4지재수집
  python3 스크립트/02_파노라마_선정_수집.py
  (중간에 멈춰도 다시 실행하면 이어서 진행. 외부 패키지 필요 없음)

출력 (결과/)
  02_메타데이터_캐시.json   조회 결과 캐시
  02_선정.csv               접근로별 선정 결과(1행 = 1접근로)
  영상/{교차로id}/{교차로id}_{접근로번호}_{방위}.jpg
  02_교차로.geojson / 02_파노라마.geojson / 02_시선.geojson   QGIS 확인용
"""
import os, sys, csv, json, math, time, threading, urllib.parse, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

API_KEY = os.environ.get("GSV_API_KEY", "")   # 12/2: 키는 터미널에서 입력(파일에 저장하지 않음)
BASE = Path(__file__).resolve().parents[1]
RES = BASE / "결과"
Q_CSV, LEG_CSV = RES / "01_조회지점.csv", RES / "01_접근로.csv"
CACHE = RES / "02_메타데이터_캐시.json"
IMG_DIR = RES / "영상"
MIN_M, MAX_M, ANG_TOL, RADIUS = 10, 50, 30, 10
SIZE, FOV, PITCH, WORKERS = "640x640", 90, 0, 8
META_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"
IMG_URL = "https://maps.googleapis.com/maps/api/streetview"

def hav(a, b, c, d):
    R = 6371000.0; p1, p2 = math.radians(a), math.radians(c)
    x = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))
def bearing(a, b, c, d):
    p1, p2, dl = math.radians(a), math.radians(c), math.radians(d - b)
    y = math.sin(dl) * math.cos(p2); x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360
def adiff(a, b): v = abs(a - b) % 360; return min(v, 360 - v)
def compass(b): return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int(((b + 22.5) % 360) // 45)]

def get(url, params, binary=False):
    u = url + "?" + urllib.parse.urlencode(params)
    for i in range(3):
        try:
            with urllib.request.urlopen(u, timeout=30) as r:
                body = r.read()
                return (r.headers.get("Content-Type", ""), body) if binary else json.loads(body)
        except Exception as e:
            if i == 2: return ("", b"") if binary else {"status": "REQUEST_FAILED", "error": str(e)}
            time.sleep(1 + i)

def main():
    if "여기에" in API_KEY or not API_KEY:
        sys.exit("GSV_API_KEY를 설정하세요.")
    rows = list(csv.DictReader(open(Q_CSV, encoding="utf-8-sig")))
    legs = list(csv.DictReader(open(LEG_CSV, encoding="utf-8-sig")))
    legs_by_int = {}
    for l in legs: legs_by_int.setdefault(l["intersection_id"], []).append(l)
    try:
        cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}
    except json.JSONDecodeError:
        print("   캐시 파일이 손상되어 새로 시작합니다.")
        CACHE.rename(CACHE.with_name(CACHE.stem + "_손상.json")); cache = {}
    lock = threading.Lock()
    def save():
        with lock: snap = dict(cache)
        tmp = CACHE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f: json.dump(snap, f)
        os.replace(tmp, CACHE)

    # 1) 메타데이터 조회 (무료, 이어받기)
    done = {tuple(k.split(",")) for k, v in cache.items() if v.get("status") in ("OK", "ZERO_RESULTS", "NOT_FOUND")}
    todo = sorted({(r["q_lat"], r["q_lon"]) for r in rows} - done)
    print(f"[1/3] 메타데이터 조회: {len(todo):,}건 (캐시 {len(cache):,}건)")
    # 키·결제 확인: 첫 조회가 거부되면 바로 멈춘다
    if todo:
        k0 = todo[0]
        j0 = get(META_URL, {"location": f"{k0[0]},{k0[1]}", "radius": RADIUS, "source": "outdoor", "key": API_KEY})
        if j0.get("status") in ("REQUEST_DENIED", "OVER_QUERY_LIMIT", "INVALID_REQUEST"):
            sys.exit(f"API 거부: {j0.get('status')} - {j0.get('error_message', '')}")
    def meta(k):
        j = get(META_URL, {"location": f"{k[0]},{k[1]}", "radius": RADIUS, "source": "outdoor", "key": API_KEY})
        with lock: cache[",".join(k)] = j
    n = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for _ in ex.map(meta, todo):
            n += 1
            if n % 500 == 0:
                print(f"   {n:,}/{len(todo):,}"); save()
    save()
    bad = sum(1 for v in cache.values() if v.get("status") not in ("OK", "ZERO_RESULTS"))
    if bad: print(f"   경고: 실패 응답 {bad:,}건 → 다시 실행하면 이 건만 재시도합니다. 키·할당량 오류면 아래 응답을 확인하세요.")
    if bad: print("   예:", next(v for v in cache.values() if v.get("status") not in ("OK", "ZERO_RESULTS")))

    # 2) 접근로별 선정
    print("[2/3] 접근로별 파노라마 선정")
    by_leg = {}
    for r in rows: by_leg.setdefault(r["leg_id"], []).append(r)
    out = []
    for l in legs:
        iid, lid, lb = l["intersection_id"], l["leg_id"], float(l["leg_bearing"])
        others = [float(o["leg_bearing"]) for o in legs_by_int[iid] if o["leg_id"] != lid]
        qs = by_leg.get(lid, [])
        nlat, nlon = (float(qs[0]["node_lat"]), float(qs[0]["node_lon"])) if qs else (None, None)
        cands = {}
        for q in qs:
            j = cache.get(f'{q["q_lat"]},{q["q_lon"]}', {})
            if j.get("status") != "OK" or "Google" not in j.get("copyright", ""): continue
            plat, plon = j["location"]["lat"], j["location"]["lng"]
            dn = hav(nlat, nlon, plat, plon); bn = bearing(nlat, nlon, plat, plon)
            if not (MIN_M <= dn <= MAX_M): continue
            if adiff(bn, lb) > ANG_TOL: continue
            if others and min(adiff(bn, o) for o in others) < adiff(bn, lb): continue
            cands[j["pano_id"]] = (dn, plat, plon, j.get("date", ""), bn)
        rec = {"intersection_id": iid, "leg_id": lid, "leg_no": lid.split("_")[1], "leg_bearing": lb,
               "leg_compass": compass(lb), "n_legs": l.get("n_legs", ""), "n_candidates": len(cands),
               "status": "파노라마 없음", "pano_id": "", "pano_lat": "", "pano_lon": "", "pano_date": "",
               "dist_to_node_m": "", "heading": "", "image": "", "node_lat": nlat, "node_lon": nlon}
        if cands:
            pid, (dn, plat, plon, date, bn) = min(cands.items(), key=lambda kv: kv[1][0])
            hd = round(bearing(plat, plon, nlat, nlon), 1)
            img = f"영상/{iid}/{iid}_{rec['leg_no']}_{compass(lb)}.jpg"
            rec.update(status="선정", pano_id=pid, pano_lat=plat, pano_lon=plon, pano_date=date,
                       dist_to_node_m=round(dn, 1), heading=hd, image=img)
        out.append(rec)

    # 3) 영상 수집 (유료 요청 → 이미 받은 것은 건너뜀)
    sel = [r for r in out if r["status"] == "선정" and not (RES / r["image"]).exists()]
    print(f"[3/3] 영상 수집: {len(sel):,}장 (이미 받은 영상 제외)")
    def dl(r):
        ct, body = get(IMG_URL, {"size": SIZE, "pano": r["pano_id"], "heading": r["heading"], "fov": FOV,
                                 "pitch": PITCH, "return_error_code": "true", "key": API_KEY}, binary=True)
        if ct.startswith("image"):
            p = RES / r["image"]; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(body); return True
        return False
    with ThreadPoolExecutor(WORKERS) as ex:
        res = list(ex.map(dl, sel))
    print(f"   성공 {sum(res):,} / 실패 {len(res) - sum(res):,}")
    for r in out:
        if r["status"] == "선정" and not (RES / r["image"]).exists(): r["status"] = "영상 실패"

    with open(RES / "02_선정.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)

    # QGIS 확인용 레이어
    def fc(feats): return {"type": "FeatureCollection", "features": feats}
    nodes = {}
    for r in out:
        if r["node_lat"] is not None: nodes[r["intersection_id"]] = (r["node_lat"], r["node_lon"])
    cnt = {}
    for r in out: cnt[r["intersection_id"]] = cnt.get(r["intersection_id"], 0) + (r["status"] == "선정")
    json.dump(fc([{"type": "Feature", "properties": {"intersection_id": k, "n_collected": cnt.get(k, 0),
                   "n_legs": len(legs_by_int[k])}, "geometry": {"type": "Point", "coordinates": [v[1], v[0]]}}
                  for k, v in nodes.items()]), open(RES / "02_교차로.geojson", "w", encoding="utf-8"), ensure_ascii=False)
    ok = [r for r in out if r["status"] == "선정"]
    json.dump(fc([{"type": "Feature", "properties": {k: r[k] for k in ("intersection_id", "leg_id", "leg_compass", "pano_id",
                   "pano_date", "dist_to_node_m", "heading", "image")},
                   "geometry": {"type": "Point", "coordinates": [r["pano_lon"], r["pano_lat"]]}} for r in ok]),
              open(RES / "02_파노라마.geojson", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(fc([{"type": "Feature", "properties": {"leg_id": r["leg_id"], "heading": r["heading"]},
                   "geometry": {"type": "LineString", "coordinates": [[r["pano_lon"], r["pano_lat"]], [r["node_lon"], r["node_lat"]]]}}
                  for r in ok]), open(RES / "02_시선.geojson", "w", encoding="utf-8"), ensure_ascii=False)

    from collections import Counter
    print("\n=== 요약 ===")
    print("교차로별 수집 방향 수:", dict(sorted(Counter(cnt.values()).items())))
    print("접근로 상태:", dict(Counter(r["status"] for r in out)))
    ds = sorted(float(r["dist_to_node_m"]) for r in ok)
    if ds: print(f"노드까지 거리(m): 최소 {ds[0]:.1f} / 중앙값 {ds[len(ds)//2]:.1f} / 최대 {ds[-1]:.1f}")
    print("촬영 연도:", dict(sorted(Counter(r["pano_date"][:4] for r in ok).items())))

if __name__ == "__main__":
    main()

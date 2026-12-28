# -*- coding: utf-8 -*-
"""10i-2 사진 자동 판정용 기하 특징: 카메라 방향과 '촬영 지점→교차로 중심' 방향의 차이, 중심까지 거리, 파노라마 촬영 연도
교차로 중심: 방법 1 사진은 10_M1_07(현재 선정)의 osm_id → 10_M1_01, 육안 판정만 있는 사진은 파일 이름의 osm_id → 09_GSV_01
파노라마 위치: 메타데이터 캐시 4개(09_GSV_02·04, 10_M1_02·04)에서 pano_id로 찾음. 카메라 방향 = 파일 이름 끝 숫자"""
import csv, json, math, os
from pathlib import Path
V2 = Path(__file__).resolve().parents[2]; R9 = V2 / "09_GSV_신규교차로/3_결과"; M1 = V2 / "10_방법1/3_결과"
def items(p): return {str(I["osm_id"]): (float(I["lat"]), float(I["lon"])) for I in json.load(open(p, encoding="utf-8"))["items"]}
C10, C09 = items(M1 / "10_M1_01_접근로.json"), items(R9 / "09_GSV_01_접근로.json")
LOC = {}
for p in (R9 / "09_GSV_02_메타데이터캐시.json", R9 / "09_GSV_04_사고메타데이터캐시.json", M1 / "10_M1_02_메타데이터캐시.json", M1 / "10_M1_04_사고메타데이터캐시.json"):
    for j in json.load(open(p, encoding="utf-8")).values():
        if j.get("status") == "OK": LOC[j["pano_id"]] = (j["location"]["lat"], j["location"]["lng"], j.get("date", ""))
cur = {}
for f in ("10_M1_07_사고별_VCI.csv", "10_M1_07_사고없는접근로_VCI.csv"):
    for r in csv.DictReader(open(M1 / f, encoding="utf-8-sig")):
        if r["image"]: cur.setdefault(r["image"], r["osm_id"])
F = [r["image"] for r in csv.DictReader(open(M1 / "10_M1_09_사진특징.csv", encoding="utf-8-sig"))]
out = []; miss = 0
for img in F:
    b = os.path.basename(img)[:-4]; parts = b.split("_"); h = float(parts[-1]); pid = "_".join(parts[1:-1]); oid = parts[0]
    c = C10.get(cur[img]) if img in cur else C09.get(oid)
    L = LOC.get(pid)
    if not c or not L: miss += 1; out.append(dict(image=img, ang=-1, dist=-1, yr=-1)); continue
    dy = (c[0] - L[0]) * 111320; dx = (c[1] - L[1]) * 111320 * math.cos(math.radians(c[0])); d = math.hypot(dx, dy)
    bb = math.degrees(math.atan2(dx, dy)) % 360; a = abs((h - bb + 180) % 360 - 180)
    out.append(dict(image=img, ang=round(a, 1), dist=round(d, 1), yr=int(L[2][:4]) if L[2][:4].isdigit() else -1))
with open(M1 / "10_M1_09_사진기하.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print("사진", len(out), "위치·중심 못 찾음", miss)

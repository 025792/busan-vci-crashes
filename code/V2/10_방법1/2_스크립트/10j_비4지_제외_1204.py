# -*- coding: utf-8 -*-
"""10j 코드가 4지로 잘못 분류한 교차로 제외 (12/4 연구 지시 '제외해줘')
근거 자료: 02_OSM/3_결과/02k_4지판별_검토판/02k_4지판별_판정.csv — 코드 4지 중 두 갈래 사이각 10° 미만·버스 전용로 갈래 126개를 사람이 위성사진으로 판정(12/4)
제외 = 판정이 '교차로 아님'·'3지'·'5지 이상'인 93개(판단 불가 19개·4지 맞음 14개는 그대로). 방법 1·2 모두 같은 4지 목록을 쓰므로 함께 제외
방식: 분석 입력 파일에서 이 교차로의 행을 뺌(원본은 3_결과/보관_비4지제외전_1204에 복사). 사고는 다른 교차로로 다시 배정하지 않음(다시 배정하면 새 사진 수집 필요)
출력: 3_결과/10_M1_11_비4지_제외교차로.csv"""
import csv, json, shutil
from pathlib import Path
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"; M2 = V2 / "11_방법2/3_결과"; BK = M1 / "보관_비4지제외전_1204"; BK.mkdir(exist_ok=True)
K = list(csv.DictReader(open(V2 / "02_OSM/3_결과/02k_4지판별_검토판/02k_4지판별_판정.csv", encoding="utf-8-sig")))
X = {r["osm_id"]: r for r in K if r["판정"] in ("교차로 아님", "3지", "5지 이상")}
with open(M1 / "10_M1_11_비4지_제외교차로.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["osm_id", "사람_판정", "메모"]); [w.writerow([o, r["판정"], r["메모"]]) for o, r in X.items()]
print("제외 교차로", len(X))
def keep(o): return str(o) not in X
for p in (M1 / "10_M1_01_접근로.json", M2 / "11_M2_01_접근로.json"):
    if not (BK / p.name).exists(): shutil.copy2(p, BK / p.name)
    d = json.load(open(BK / p.name, encoding="utf-8")); n0 = len(d["items"]); d["items"] = [i for i in d["items"] if keep(i["osm_id"])]
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False); print(p.name, n0, "→", len(d["items"]))
for name in ("10_M1_03_선정.csv", "10_M1_04_사고배정.csv", "10_M1_05_행별_VCI.csv", "13_중심전체_선정.csv", "13_중심_05_행별_VCI.csv", "10_M1_10_진출전용_접근로.csv"):
    p = M1 / name
    if not (BK / name).exists(): shutil.copy2(p, BK / name)
    R = list(csv.DictReader(open(BK / name, encoding="utf-8-sig"))); fn = list(R[0].keys())
    S = [r for r in R if keep(r["osm_id"])]
    with open(p, "w", newline="", encoding="utf-8-sig") as f: w = csv.DictWriter(f, fieldnames=fn); w.writeheader(); w.writerows(S)
    print(name, len(R), "→", len(S))

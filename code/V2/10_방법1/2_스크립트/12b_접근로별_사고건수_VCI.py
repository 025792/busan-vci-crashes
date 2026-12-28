# -*- coding: utf-8 -*-
"""12b 접근로별 사고 건수·VCI 표(12/3 연구 요청) — 12_음이항·14m 그래프와 같은 자료
행 = 접근로(VCI가 있는 것만, 상태 '완료'). VCI: 사고 있는 접근로 = 사고 지점 사진 VCI 평균, 사고 없는 접근로 = 교차로 중심 기준 사진 VCI
출력: 3_결과/12_접근로별_사고건수_VCI.csv"""
import csv, json, collections
from pathlib import Path
V2 = Path(__file__).resolve().parents[2]; M1 = V2 / "10_방법1/3_결과"
G = {"motorway": "간선", "trunk": "간선", "primary": "간선", "secondary": "보조간선", "tertiary": "집산"}
cnt = collections.Counter(r["leg_id"] for r in csv.DictReader(open(M1 / "10_M1_04_사고배정.csv", encoding="utf-8-sig")))
va = collections.defaultdict(list)
for r in csv.DictReader(open(M1 / "10_M1_07_사고별_VCI.csv", encoding="utf-8-sig")):
    if r["상태"] == "완료": va[r["leg_id"]].append(float(r["VCI_static11"]))
vz = {r["leg_id"]: float(r["VCI_static11"]) for r in csv.DictReader(open(M1 / "10_M1_07_사고없는접근로_VCI.csv", encoding="utf-8-sig")) if r["상태"] == "완료"}
M2 = {l["leg_id"]: l for I in json.load(open(V2 / "11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"] for l in I["legs"] if l.get("link_id")}
out = []
for I in json.load(open(M1 / "10_M1_01_접근로.json", encoding="utf-8"))["items"]:
    for l in I["legs"]:
        k = l["leg_id"]; n = cnt.get(k, 0)
        if n and va.get(k): v, base, npho = sum(va[k]) / len(va[k]), "사고 지점 사진 평균", len(va[k])
        elif not n and k in vz: v, base, npho = vz[k], "교차로 중심 기준 사진", 1
        else: continue
        m2 = M2.get(k); ln = sp = typ = ""
        if m2:
            ln, sp = int(float(m2["LANES"])), int(float(m2["MAX_SPD"]))
            typ = f"{'편도 2+' if ln >= 2 else '편도 1'}, {'50 이상' if sp >= 50 else '50 미만'}"
        out.append(dict(leg_id=k, osm_id=I["osm_id"], 사고건수=n, VCI=round(v, 6), VCI_기준=base, VCI_사고수반영=npho if n else "",
                        사고중_VCI없음=(n - npho) if n else "", OSM도로등급=G.get((l.get("highway") or "").replace("_link", ""), "국지"),
                        방법2_대상="예" if m2 else "아니오", 편도차로수=ln, 제한속도=sp, 방법2_유형=typ))
with open(M1 / "12_접근로별_사고건수_VCI.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), sum(r["사고건수"] for r in out), sum(1 for r in out if r["방법2_대상"] == "예"), sum(r["사고건수"] for r in out if r["방법2_대상"] == "예"))

# -*- coding: utf-8 -*-
"""10m (12/5 17시 연구 결정 '기존 선정 유지'): 규칙 보강 재분석에서 기존 교차로의 기존 기준점 사진이 바뀐 문제 수정
원인: 재조회로 메타데이터 캐시에 파노라마가 늘어 몇 cm 더 가까운 옆길 파노라마가 골라짐(바뀐 사진의 카메라–교차로 방향 차 중앙 약 40°, 정상 14°)
처리: (접근로, 기준, 사고번호)가 보강 전에도 있고 같은 교차로·같은 접근로 방위(1° 이내)면 보강 전 선정 행을 그대로 씀. 새 4지·새 기준점만 새 선정
대상: 10_M1_03_선정 + 10_M1_05_행별_VCI, 13_중심전체_선정 + 13_중심_05_행별_VCI. 바꾸기 전 파일은 3_결과/보관_선정유지전_1205"""
import csv, shutil
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "3_결과"; O = R / "보관_규칙보강전_1205"; B = R / "보관_선정유지전_1205"; B.mkdir(exist_ok=True)
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def wc(p, rows, cols):
    with open(p, "w", newline="", encoding="utf-8-sig") as f: w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
for sel, vci in (("10_M1_03_선정.csv", "10_M1_05_행별_VCI.csv"), ("13_중심전체_선정.csv", "13_중심_05_행별_VCI.csv")):
    for f in (sel, vci):
        if not (B / f).exists(): shutil.copy2(R / f, B / f)
    N = rc(B / sel); Oo = {(r["leg_id"], r["기준"], r["acdnt_no"]): r for r in rc(O / sel)}
    out, kept, chg = [], 0, 0
    for r in N:
        o = Oo.get((r["leg_id"], r["기준"], r["acdnt_no"]))
        if o and o["osm_id"] == r["osm_id"] and abs(float(o["leg_bearing"] or 0) - float(r["leg_bearing"] or 0)) <= 1:
            if (o["상태"], o["pano_id"]) != (r["상태"], r["pano_id"]): chg += 1
            out.append(o); kept += 1
        else: out.append(r)
    wc(R / sel, out, list(N[0].keys()))
    V = rc(B / vci); have = {r["image"] for r in V}; add = [r for r in rc(O / vci) if r["image"] and r["image"] not in have]
    wc(R / vci, V + add, list(V[0].keys()))
    print(f"{sel}: 행 {len(out):,} · 보강 전 행 유지 {kept:,}(그중 선정이 달랐던 {chg:,}) · 새 선정 {len(out) - kept:,} / {vci}: 보강 전 VCI 행 {len(add):,} 추가")

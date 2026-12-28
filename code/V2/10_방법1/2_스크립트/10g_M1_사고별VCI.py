# -*- coding: utf-8 -*-
"""
10g 방법 1 사고별 VCI 정리 (12/2)
입력: 10_M1_04_사고배정.csv(사고 15,521건), 10_M1_03_선정.csv(사진), 10_M1_05_행별_VCI.csv(VCI), TAAS 원자료(사고 속성),
      사진 판정(09_GSV_신규교차로/3_결과의 06·07·08·10 판정 + 10_M1_검수_판정.csv), 11_M2_01_접근로.json(방법 2 대상·표준링크)
출력: 3_결과/10_M1_07_사고별_VCI.csv (사고 1건 = 1행), 3_결과/10_M1_07_사고없는접근로_VCI.csv (사고 0건 접근로 1개 = 1행)
사진이 아직 없거나 VCI가 없으면 VCI 칸은 비우고 '상태'에 이유를 적는다(다운로드·합치기 후 다시 실행)
"""
import csv, json
from pathlib import Path
B = Path(__file__).resolve().parents[1]; V2 = B.parent; RES = B / "3_결과"; R09 = V2 / "09_GSV_신규교차로" / "3_결과"
def rc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
AS = rc(RES / "10_M1_04_사고배정.csv"); SEL = rc(RES / "10_M1_03_선정.csv")
VCI = {r["image"]: r for r in rc(RES / "10_M1_05_행별_VCI.csv") if r.get("VCI_static11")}
T = {r["acdnt_no"]: r for r in rc(V2 / "01_TAAS_원자료/3_결과/01_TAAS_부산_교차로사고_2016_2025_수집20261110.csv")}
J = {}
for f in ["10_M1_자동판정.csv", "09_GSV_06_사진검수_판정.csv", "09_GSV_07_저VCI_재검수_노출이상삭제.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_10_추가_검수_판정.csv", "10_M1_검수_판정.csv"]:
    for d in (R09, RES):
        if (d / f).exists():
            for r in rc(d / f): J[r["image"]] = r.get("판정", "")
M2 = json.load(open(V2 / "11_방법2/3_결과/11_M2_01_접근로.json", encoding="utf-8"))["items"]
m2_osm = {str(I["osm_id"]) for I in M2}; m2_link = {l["leg_id"]: l for I in M2 for l in I["legs"] if l.get("link_id")}
sel_acc = {r["acdnt_no"]: r for r in SEL if r["기준"] == "사고"}
OUTL = {r["leg_id"] for r in rc(RES / "10_M1_10_진출전용_접근로.csv")}   # 12/3 연구 지시: 진출 전용 접근로(진입 차로 없음) 제외
def photo_l(s, lid):
    d = photo(s)
    if lid in OUTL: d["상태"] = "진출 전용 제외"
    return d
def photo(s):
    if s is None: return dict(image="", pano_id="", 촬영연월="", 기준에서_m="", VCI_static11="", 동적요소_비율="", 사진판정="", 상태="선정 행 없음")
    if s["상태"] != "선정": return dict(image="", pano_id="", 촬영연월="", 기준에서_m="", VCI_static11="", 동적요소_비율="", 사진판정="", 상태="사진 후보 없음")
    v = VCI.get(s["image"]); exists = (R09 / s["image"]).exists(); j = J.get(s["image"], "")
    st = "완료" if v else ("VCI 대기" if exists else "다운로드 대기")
    if v and j and j != "적합": st = f"검수 제외({j})"
    return dict(image=s["image"], pano_id=s["pano_id"], 촬영연월=s["date"], 기준에서_m=s["기준에서_m"], VCI_static11=v["VCI_static11"] if v else "",
                동적요소_비율=v["동적요소_비율"] if v else "", 사진판정=j or ("미검수" if v else ""), 상태=st)
out = []
for a in AS:
    t = T.get(a["acdnt_no"], {}); s = sel_acc.get(a["acdnt_no"]); l2 = m2_link.get(a["leg_id"])
    out.append(dict(acdnt_no=a["acdnt_no"], 연도=a["acdnt_year"], 발생일=t.get("ACDNT_DATE", ""), 시=t.get("ACDNT_HOUR", ""), osm_id=a["osm_id"], leg_id=a["leg_id"],
                    위도=a["LAT_WGS84"], 경도=a["LON_WGS84"], 도로선거리_m=a.get("도로선거리_m", ""), 사고유형_대=t.get("acdnt_hdc", ""), 사고유형=t.get("acdnt_dc", ""),
                    법규위반=t.get("lrg_violt_1_dc", ""), 가해자연령=t.get("acdnt_age_1_dc", ""), 심각도=t.get("acdnt_gae_dc", ""),
                    사망=a["dprs_cnt"], 중상=a["sep_cnt"], 경상=a["slp_cnt"], 부상신고=a["inj_aplcnt_cnt"], EPDO_TAAS=a["EPDO_TAAS"],
                    방법2_대상=("예" if a["osm_id"] in m2_osm and l2 else "아니오"), 차로수=l2["LANES"] if l2 else "", 제한속도=l2["MAX_SPD"] if l2 else "", **photo_l(s, a["leg_id"])))
with open(RES / "10_M1_07_사고별_VCI.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
z = []
for s in SEL:
    if s["기준"] != "정지선": continue
    l2 = m2_link.get(s["leg_id"])
    z.append(dict(osm_id=s["osm_id"], leg_id=s["leg_id"], 방법2_대상=("예" if s["osm_id"] in m2_osm and l2 else "아니오"),
                  차로수=l2["LANES"] if l2 else "", 제한속도=l2["MAX_SPD"] if l2 else "", **photo_l(s, s["leg_id"])))
with open(RES / "10_M1_07_사고없는접근로_VCI.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(z[0])); w.writeheader(); w.writerows(z)
import collections
print("사고별:", len(out), dict(collections.Counter(r["상태"] for r in out)))
print("사고 없는 접근로:", len(z), dict(collections.Counter(r["상태"] for r in z)))

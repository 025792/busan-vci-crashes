# -*- coding: utf-8 -*-
"""10i-1 사진 자동 판정용 특징 추출 (12/2 연구 요청: 육안 검수 대신 육안 판정 자료로 학습한 자동 판정)
대상 = 육안 판정이 있는 사진(09_GSV_06·07·08) ∪ 방법 1 VCI 사진(10_M1_07 두 파일)
특징(사진 1장당 106개):
  · 의미분할(Cityscapes 19클래스) 비율: 전체 19 / 위·가운데·아래 띠 19×3 / 가운데 세로 띠(가운데·아래) 19
  · 보이는 클래스 수, 정적 11클래스 엔트로피(VCI)
  · 밝기(회색조 160×160): 평균, 표준편차, 매우 밝은(>250)·매우 어두운(<5) 화소 비율
실행: python3 10i_사진자동판정_특징.py [최대초]  → 3_결과/10_M1_09_사진특징.csv 에 이어 붙임(이미 한 사진은 건너뜀)"""
import csv, os, sys, time, math
from pathlib import Path
import numpy as np
from PIL import Image
V2 = Path(__file__).resolve().parents[2]; R9 = V2 / "09_GSV_신규교차로/3_결과"; OUT = V2 / "10_방법1/3_결과/10_M1_09_사진특징.csv"
T0 = time.time(); LIM = float(sys.argv[1]) if len(sys.argv) > 1 else 1e9
imgs = []
for f in ("09_GSV_06_사진검수_판정.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_07_저VCI_재검수.csv"):
    imgs += [r["image"] for r in csv.DictReader(open(R9 / f, encoding="utf-8-sig"))]
for f in ("10_M1_07_사고별_VCI.csv", "10_M1_07_사고없는접근로_VCI.csv"):
    imgs += [r["image"] for r in csv.DictReader(open(V2 / "10_방법1/3_결과" / f, encoding="utf-8-sig")) if r["image"]]
if os.environ.get("EXTRA_SEL"):   # 12/2 민감도: 추가 선정 파일의 사진도 특징 추출
    imgs += [r["image"] for r in csv.DictReader(open(V2 / "10_방법1/3_결과" / os.environ["EXTRA_SEL"], encoding="utf-8-sig")) if r["상태"] == "선정"]
imgs = list(dict.fromkeys(imgs))
done = set()
if OUT.exists(): done = {r["image"] for r in csv.DictReader(open(OUT, encoding="utf-8-sig"))}
STATIC = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]   # road, sidewalk, building, wall, fence, pole, light, sign, vegetation, terrain, sky
IMG2OSM = {}   # 12/5 규칙 보강: 교차로 번호가 바뀐 4지는 분할 파일이 선정 행의 osm_id 폴더에 있음(09c npy_of)
for f in ("10_M1_07_사고별_VCI.csv", "10_M1_07_사고없는접근로_VCI.csv"):
    for r in csv.DictReader(open(V2 / "10_방법1/3_결과" / f, encoding="utf-8-sig")):
        if r["image"]: IMG2OSM.setdefault(r["image"], r["osm_id"])
def seg_path(img):
    b = os.path.basename(img)[:-4]; p = R9 / "09_GSV_05_세그멘테이션" / b.split("_")[0] / f"{b}_seg.npy"
    if not p.exists() and img in IMG2OSM: p = R9 / "09_GSV_05_세그멘테이션" / IMG2OSM[img] / f"{b}_seg.npy"
    return p
def prop(a): return np.bincount(a.ravel(), minlength=19)[:19] / a.size
cols = (["image"] + [f"p{c}" for c in range(19)] + [f"t{c}" for c in range(19)] + [f"m{c}" for c in range(19)] + [f"b{c}" for c in range(19)]
        + [f"c{c}" for c in range(19)] + ["n_cls", "vci", "br_mean", "br_std", "br_hi", "br_lo"])
new = not OUT.exists(); f = open(OUT, "a", newline="", encoding="utf-8-sig"); w = csv.writer(f)
if new: w.writerow(cols)
n = miss = 0
for img in imgs:
    if img in done: continue
    if time.time() - T0 > LIM: break
    sp = seg_path(img)
    if not sp.exists() or not (R9 / img).exists(): miss += 1; continue
    a = np.load(sp); H = a.shape[0]; t3 = H // 3
    p = prop(a); s = p[STATIC]; s = s / s.sum() if s.sum() > 0 else s; s = s[s > 0]
    g = np.asarray(Image.open(R9 / img).convert("L").resize((160, 160)), float)
    row = [img] + list(p) + list(prop(a[:t3])) + list(prop(a[t3:2 * t3])) + list(prop(a[2 * t3:])) + list(prop(a[t3:, t3:2 * t3])) \
          + [int((p > 0.001).sum()), float(-(s * np.log2(s)).sum()), g.mean(), g.std(), (g > 250).mean(), (g < 5).mean()]
    w.writerow([row[0]] + [round(float(v), 5) for v in row[1:]]); n += 1
    if n % 500 == 0: f.flush()
f.close(); print(f"이번 {n:,}장 · 전체 대상 {len(imgs):,} · 완료 {len(done) + n:,} · 분할/영상 없음 {miss}", flush=True)

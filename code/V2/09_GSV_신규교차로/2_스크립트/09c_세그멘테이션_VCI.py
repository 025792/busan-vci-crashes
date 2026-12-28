# -*- coding: utf-8 -*-
"""
09c 신규 교차로 GSV 의미분할 + VCI (맥에서 실행)
- 모델·후처리: 08-03과 같음 (facebook/mask2former-swin-base-IN21k-cityscapes-panoptic, Cityscapes 19클래스, 원 해상도 640x640)
- 대상: 3_결과/09_GSV_03_선정.csv 중 상태='선정' 행이 쓰는 고유 영상
- VCI = −Σ pᵢ log₂ pᵢ, pᵢ = 정적 11클래스 면적 비율(합 1로 다시 맞춤), 가중치 없음 (Shannon, 1948; Cai et al., 2022)
  동적 8클래스(person·rider·car·truck·bus·train·motorcycle·bicycle) 제외
출력
  3_결과/09_GSV_05_세그멘테이션/{osm_id}/{영상이름}_seg.npy
  3_결과/09_GSV_05_영상별_클래스비율.csv  (영상 1행)
  3_결과/09_GSV_05_행별_VCI.csv          (선정 행 1행 = 사고 1건 또는 사고 0건 접근로 1개)
중간에 멈춰도 다시 실행하면 이어서 한다
"""
import json, csv, time, math, os
from pathlib import Path
import numpy as np, torch
from PIL import Image
from transformers import Mask2FormerForUniversalSegmentation, Mask2FormerImageProcessor

RES = Path(__file__).resolve().parents[1] / "3_결과"; SEG = RES / "09_GSV_05_세그멘테이션"
M1 = os.environ.get("GSV_M1") == "1"   # 12/2 방법 1: 선정·출력은 10_방법1, 영상·분할 결과는 09와 공유
OUTD = RES.parents[1] / "10_방법1" / "3_결과" if M1 else RES; SELF = OUTD / (os.environ.get("M1_SEL", "10_M1_03_선정.csv") if M1 else "09_GSV_03_선정.csv"); PFX = os.environ.get("M1_PFX", "10_M1_05") if M1 else "09_GSV_05"   # 12/2: 민감도용 선정 파일·출력 이름 지정
MODEL = "facebook/mask2former-swin-base-IN21k-cityscapes-panoptic"; BATCH = 4
DEV = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
DYN = ["person", "rider", "car", "truck", "bus", "train", "motorcycle", "bicycle"]
rows = list(csv.DictReader(open(SELF, encoding="utf-8-sig")))
ok = [r for r in rows if r["상태"] == "선정" and (RES / r["image"]).exists()]
imgs = {}
for r in ok: imgs.setdefault(r["image"], r)
# 12/2: 방법 2 대상 교차로(11_M2_01_접근로.json, 2,445곳) 사진을 먼저 처리(순서만 바꿈, 결과 같음)
_m2 = Path(__file__).resolve().parents[2] / "11_방법2" / "3_결과" / "11_M2_01_접근로.json"
if M1 and _m2.exists():
    _ids = {str(I["osm_id"]) for I in json.load(open(_m2, encoding="utf-8"))["items"]}
    imgs = dict(sorted(imgs.items(), key=lambda kv: str(kv[1]["osm_id"]) not in _ids))
    print(f"방법 2 교차로 사진 먼저: {sum(1 for v in imgs.values() if str(v['osm_id']) in _ids):,}장", flush=True)
if os.environ.get("VCI_ORDER") == "reverse":   # 12/2: 두 번째 터미널용 — 목록 끝부터 처리(첫 번째 프로세스와 겹치지 않게)
    imgs = dict(reversed(list(imgs.items()))); print("역순 처리", flush=True)
print(f"선정 행 {len(ok):,} · 고유 영상 {len(imgs):,}장 · 장치 {DEV}")
proc = Mask2FormerImageProcessor.from_pretrained(MODEL)
model = Mask2FormerForUniversalSegmentation.from_pretrained(MODEL).to(DEV).eval()
id2 = model.config.id2label; CLS = [id2[i] for i in sorted(id2)]; assert len(CLS) == 19
ST = [i for i, c in enumerate(CLS) if c not in DYN]; assert len(ST) == 11
def H(p):
    p = p[p > 0]; p = p / p.sum(); return float(-(p * np.log2(p)).sum())
@torch.no_grad()
def run(ims):
    x = proc(images=ims, return_tensors="pt").to(DEV); o = model(**x)
    return [m.cpu().numpy().astype(np.uint8) for m in proc.post_process_semantic_segmentation(o, target_sizes=[im.size[::-1] for im in ims])]
def npy_of(img, oid): return SEG / str(oid) / (Path(img).stem + "_seg.npy")
stats, buf, t0 = {}, [], time.time()
def add(img, r, sem):
    c = np.bincount(sem.ravel(), minlength=19)[:19] / sem.size
    d = {"image": img, "osm_id": r["osm_id"], "pano_id": r["pano_id"], "date": r["date"], "heading": r["heading"]}
    d.update({CLS[i]: float(c[i]) for i in range(19)})
    d["VCI_static11"] = H(c[ST]); d["VCI_all19"] = H(c); d["동적요소_비율"] = float(c[[CLS.index(k) for k in DYN]].sum())
    stats[img] = d
def flush():
    if not buf: return
    for (img, r, _), sem in zip(buf, run([im for _, _, im in buf])):
        f = npy_of(img, r["osm_id"]); f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.stem + f".{os.getpid()}.tmp.npy"); np.save(tmp, sem); os.replace(tmp, f); add(img, r, sem)   # 12/2: 두 프로세스 동시 실행 대비 원자적 저장
    buf.clear()
for n, (img, r) in enumerate(imgs.items(), 1):
    f = npy_of(img, r["osm_id"])
    done_ = False
    if f.exists():
        try: add(img, r, np.load(f)); done_ = True
        except Exception: done_ = False   # 다른 프로세스가 쓰는 중이면 다시 분할
    if not done_:
        buf.append((img, r, Image.open(RES / img).convert("RGB")))
        if len(buf) >= BATCH: flush()
    if n % 200 == 0:
        v = n / (time.time() - t0); print(f"  {n:,}/{len(imgs):,} · 남은 약 {(len(imgs) - n) / v / 60:.0f}분", flush=True)
flush()
keys = list(next(iter(stats.values())).keys())
with open(OUTD / f"{PFX}_영상별_클래스비율.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(stats.values())
out = []
for r in rows:
    s = stats.get(r["image"]) if r["상태"] == "선정" else None
    out.append({"leg_id": r["leg_id"], "osm_id": r["osm_id"], "기준": r["기준"], "acdnt_no": r["acdnt_no"], "상태": r["상태"] if s or r["상태"] != "선정" else "파일 없음",
                "image": r["image"] if s else "", "date": r["date"] if s else "", "LANES": r["LANES"], "MAX_SPD": r["MAX_SPD"],
                "VCI_static11": round(s["VCI_static11"], 6) if s else "", "동적요소_비율": round(s["동적요소_비율"], 6) if s else ""})
with open(OUTD / f"{PFX}_행별_VCI.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
v = sorted(s["VCI_static11"] for s in stats.values())
print(f"완료: 영상 {len(stats):,}장 · VCI 최소 {v[0]:.3f} / 중앙 {v[len(v)//2]:.3f} / 최대 {v[-1]:.3f} (이론 최대 {math.log2(11):.3f})")

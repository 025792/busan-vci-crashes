# -*- coding: utf-8 -*-
"""10i-3 사진 자동 판정 (12/2 연구 결정: 육안 판정이 없는 사진은 육안 판정 자료로 학습한 모형으로 판정, 연구 설정)
학습 자료: 육안 판정(09_GSV_06·07·08) 11,564장. 12/4 연구 결정: 제외 기준 ④ 노출 이상을 연구에서 삭제 → 노출 이상 9장은 적합으로 둠(09_GSV_07_저VCI_재검수_노출이상삭제.csv, 원본은 그대로)
  · '방향 다름'(650)은 뺌: 사진 내용이 아니라 촬영 위치·방향 문제이고, 현재 선정 규칙(들어가는 쪽 차로, 1차 '방향 다름' 파노라마 제외)이 처리함
특징: 10_M1_09_사진특징.csv (의미분할 비율 95개 + 클래스 수·VCI + 밝기 4개)
모형: HistGradientBoostingClassifier(max_iter 400, learning_rate 0.05, class_weight balanced), 임계 0.5
검증(교차로 단위 5겹 교차검증): AUC 0.965, 정밀도 0.684, 재현율 0.534, 정확도 98.4%
결과: 3_결과/10_M1_자동판정.csv (육안 판정 없는 사진만, 판정 = 적합 / 자동 제외) → 10g·10e가 육안 판정보다 먼저 읽음(육안 판정이 덮어씀)
실행: venv python3 10i_사진자동판정_학습.py"""
from pathlib import Path
import pandas as pd, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
V2 = Path(__file__).resolve().parents[2]; R9 = V2 / "09_GSV_신규교차로/3_결과"; M1 = V2 / "10_방법1/3_결과"
F = pd.read_csv(M1 / "10_M1_09_사진특징.csv", encoding="utf-8-sig")
L = {}
for f in ("09_GSV_06_사진검수_판정.csv", "09_GSV_08_재선정_검수_판정.csv", "09_GSV_07_저VCI_재검수_노출이상삭제.csv"):
    for _, r in pd.read_csv(R9 / f, encoding="utf-8-sig").iterrows(): L[r["image"]] = r["판정"]
F["lab"] = F.image.map(L); cols = [c for c in F.columns if c not in ("image", "lab")]
D = F[F.lab.notna() & (F.lab != "방향 다름")]; X, y = D[cols].values, (D.lab != "적합").astype(int).values
mk = lambda: HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, class_weight="balanced", random_state=0)
oof = np.zeros(len(D))
for tr, te in GroupKFold(5).split(X, y, D.image.str.extract(r"/(\d+)_")[0]): oof[te] = mk().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
p = oof >= 0.5; tp = (p & (y == 1)).sum()
print(f"교차검증 AUC {roc_auc_score(y, oof):.3f} · 정밀도 {tp / p.sum():.3f} · 재현율 {tp / y.sum():.3f} · 정확도 {(p.astype(int) == y).mean():.3f}")
m = mk().fit(X, y); T = set()
for f in ("10_M1_07_사고별_VCI.csv", "10_M1_07_사고없는접근로_VCI.csv"):
    x = pd.read_csv(M1 / f, encoding="utf-8-sig"); T |= set(x.loc[x["사진판정"].isin(["미검수", "적합", "자동 제외"]), "image"])
U = F[F.image.isin(T) & F.lab.isna()].copy(); U["확률"] = m.predict_proba(U[cols].values)[:, 1].round(4)
U["판정"] = np.where(U["확률"] >= 0.5, "자동 제외", "적합"); U["출처"] = "자동(육안 판정 학습, 임계 0.5)"
U[["image", "판정", "확률", "출처"]].to_csv(M1 / "10_M1_자동판정.csv", index=False, encoding="utf-8-sig"); print(U["판정"].value_counts().to_dict())

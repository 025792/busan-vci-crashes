# -*- coding: utf-8 -*-
"""15a 심사 A-2·A-4·A-5: 영상별 대안 지표 계산 → 변형별 입력 폴더 생성
VCI(기존) = 정적 11클래스 비율의 섀넌 엔트로피(log2)
D6 = 운전 방해(도로변 인공 구조물) 6클래스: building, wall, fence, pole, traffic light, traffic sign
     제외: 도로면(road, sidewalk), 자연(vegetation, terrain, sky) — (도로·하늘·식생 제외) + 근거 문헌(A-7, A-8, A-9, B-7, B-10)
D4 = D6에서 운전 정보 요소(traffic light, traffic sign) 제외 4클래스 (민감도, 본 연구의 설정)
_H = 그 클래스들끼리 다시 나눈 비율의 섀넌 엔트로피(log2), _share = 정적 11클래스 중 그 클래스들 면적 합(구성비)
SIMP = 정적 11클래스 심프슨 다양도 1−Σp²(Simpson, 1949, C-3), ALL19 = 동적 포함 19클래스 엔트로피(기존 VCI_all19)"""
import pandas as pd, numpy as np, shutil, json
from pathlib import Path
V2 = Path(__file__).resolve().parents[2]; M1 = V2/"10_방법1/3_결과"; OUT = V2/"15_방해요소VCI/3_결과"
S = ['road','sidewalk','building','wall','fence','pole','traffic light','traffic sign','vegetation','terrain','sky']
D6 = ['building','wall','fence','pole','traffic light','traffic sign']; D4 = ['building','wall','fence','pole']
src = [M1/"10_M1_05_영상별_클래스비율.csv", M1/"13_중심_05_영상별_클래스비율.csv", M1/"보관_규칙보강전_1205/10_M1_05_영상별_클래스비율.csv", V2/"09_GSV_신규교차로/3_결과/09_GSV_05_영상별_클래스비율.csv"]
C = pd.concat([pd.read_csv(f) for f in src]).drop_duplicates("image")
p = C[S].div(C[S].sum(1), axis=0)
def H(m):
    q = m.div(m.sum(1), axis=0).fillna(0).values
    with np.errstate(all="ignore"): return -np.where(q > 0, q*np.log2(q), 0).sum(1)
I = pd.DataFrame({"image": C.image, "VCI": H(p), "D6_H": H(p[D6]), "D6_share": p[D6].sum(1), "D4_H": H(p[D4]), "D4_share": p[D4].sum(1),
                  "SIMP": 1-(p**2).sum(1), "ALL19": C.get("VCI_all19")})
for k in S: I["p_"+k] = p[k].values
I.to_csv(OUT/"15a_영상별_지표.csv", index=False, encoding="utf-8-sig")
A = pd.read_csv(M1/"10_M1_07_사고별_VCI.csv", dtype=str); Z = pd.read_csv(M1/"10_M1_07_사고없는접근로_VCI.csv", dtype=str)
m = I.set_index("image")
for d, nm in ((A, "사고"), (Z, "미발생")):
    ok = d[d.상태 == "완료"]
    dif = (ok.VCI_static11.astype(float) - ok.image.map(m.VCI)).abs()
    print(nm, "완료", len(ok), "지표없음", ok.image.map(m.VCI).isna().sum(), "기존 VCI와 최대차", round(dif.max(), 4))
for v in ["VCI", "D6_H", "D6_share", "D4_H", "D4_share", "SIMP", "ALL19"]:
    o = OUT/v; o.mkdir(exist_ok=True)
    for f in ("10_M1_01_접근로.json", "10_M1_04_사고배정.csv"): shutil.copy(M1/f, o/f)
    for d, f in ((A, "10_M1_07_사고별_VCI.csv"), (Z, "10_M1_07_사고없는접근로_VCI.csv")):
        e = d.copy(); val = e.image.map(m[v])
        e.loc[e.상태 == "완료", "VCI_static11"] = val[e.상태 == "완료"].round(6).astype(str)
        e.to_csv(o/f, index=False, encoding="utf-8-sig")
print(I[["VCI","D6_H","D6_share","D4_H","D4_share","SIMP","ALL19"]].describe().round(3).to_string())
print(I[["VCI","D6_H","D6_share","D4_H","D4_share","SIMP","ALL19"]].corr(method="spearman").round(2).to_string())

# -*- coding: utf-8 -*-
"""02 교차로별 노출 대리변수 산출 (반경 150m·300m 카운트)"""
from pathlib import Path
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from pyproj import Transformer

BASE = Path.home()/"dev/졸업논문"
EXP  = BASE/"007_노출변수/결과"
ANA  = BASE/"005_GSV/결과/005_결과_분석테이블_2015_2019.csv"
OUT  = EXP/"02_결과_노출대리변수.csv"
RADII = [150, 300]
LAYERS = ["bus_stop", "poi", "subway"]

tf = Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)


def main():
    inter = pd.read_csv(ANA)[["intersection_id", "x", "y"]].dropna()
    pts = inter[["x", "y"]].to_numpy()
    out = inter[["intersection_id"]].copy()

    for lay in LAYERS:
        f = EXP/f"01_{lay}.csv"
        if not f.exists():
            print(f"  [!] {f.name} 없음 — 01 스크립트 먼저 실행"); continue
        d = pd.read_csv(f)
        X, Y = tf.transform(d.lon.values, d.lat.values)
        tree = cKDTree(np.c_[X, Y])
        for R in RADII:
            cnt = np.array([len(i) for i in tree.query_ball_point(pts, R)])
            out[f"{lay}_{R}m"] = cnt
            print(f"  {lay}_{R}m: 평균 {cnt.mean():.2f}  0건 {(cnt==0).mean()*100:.1f}%  최대 {cnt.max()}")

    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"\n저장: {OUT}  shape={out.shape}")
    print("\n상관행렬:")
    print(out.drop(columns="intersection_id").corr().round(3).to_string())


if __name__ == "__main__":
    main()

"""
03d 새 OSM 교차로(02d) ↔ 표준노드링크 노드 매칭
규칙(03 코드와 같음): 표준노드 NODE_TYPE 101~106 중 가장 가까운 노드, 50m 이내면 대응
"""
import sys, struct, math
from pathlib import Path
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[2]
TAG = sys.argv[1] if len(sys.argv) > 1 else "tol10_th45"
src = (V2 / "02_OSM/2_스크립트/02b_교차로_갈래수_재분류.py").read_text()
exec(src[src.index("A_, F_"):src.index("# ---------- 1)")]); exec(src[src.index("import struct"):src.index("recs = read_dbf")])
P = V2.parent / "V1/003_표준노드링크_매칭/입력/MOCT_NODE"
R = read_dbf(str(P) + ".dbf"); b = open(str(P) + ".shp", "rb").read(); o = 100; pts = []
while o < len(b):
    ln = struct.unpack(">i", b[o+4:o+8])[0] * 2; c = b[o+8:o+8+ln]; o += 8 + ln
    pts.append(struct.unpack("<dd", c[4:20]) if struct.unpack("<i", c[:4])[0] == 1 else (np.nan, np.nan))
N = pd.DataFrame({"NODE_ID": [r["NODE_ID"].decode().strip() for r in R], "NODE_TYPE": [r["NODE_TYPE"].decode().strip() for r in R],
                  "x": [p[0] for p in pts], "y": [p[1] for p in pts]})
N = N[N.NODE_TYPE.isin([str(t) for t in range(101, 107)])]
T = pd.read_csv(V2 / f"02_OSM/3_결과/02d_위상병합/02d_OSM_교차로_{TAG}.csv")
bx, by = tm(T.lat.values, T.lon.values, lat0=38.0, lon0=127.0, k0=1.0, FE=200000, FN=600000)
N = N[(N.x > bx.min() - 1000) & (N.x < bx.max() + 1000) & (N.y > by.min() - 1000) & (N.y < by.max() + 1000)].reset_index(drop=True)
g = {}
for i, (x, y) in enumerate(zip(N.x, N.y)): g.setdefault((int(x // 50), int(y // 50)), []).append(i)
best = []
for x, y in zip(bx, by):
    bd, bi = 1e9, -1
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for i in g.get((int(x // 50) + dx, int(y // 50) + dy), []):
                d = math.hypot(N.x[i] - x, N.y[i] - y)
                if d < bd: bd, bi = d, i
    best.append((bd, bi))
T["match_m"] = [d if d <= 50 else np.nan for d, i in best]
T["MOCT_NODE_ID"] = [N.NODE_ID[i] if d <= 50 else None for d, i in best]
T["MOCT_NODE_TYPE"] = [N.NODE_TYPE[i] if d <= 50 else None for d, i in best]
T.to_csv(V2 / f"03_표준노드링크/3_결과/03d_OSM교차로_표준노드링크_{TAG}.csv", index=False, encoding="utf-8-sig")
T = T[T.type != "교차로 아님"]
t = T.groupby("type").agg(교차로=("osm_id", "size"), 대응=("MOCT_NODE_ID", lambda s: s.notna().sum()))
t["대응률"] = (t.대응 / t.교차로 * 100).round(1); t.loc["합계"] = [t.교차로.sum(), t.대응.sum(), round(t.대응.sum() / t.교차로.sum() * 100, 1)]
print(TAG, f"부산 표준노드(101~106, 범위 안) {len(N):,}"); print(t.to_string())
dup = T.dropna(subset=["MOCT_NODE_ID"]).MOCT_NODE_ID.value_counts(); print("한 표준노드에 OSM 교차로 2곳 이상 붙은 노드:", int((dup > 1).sum()))

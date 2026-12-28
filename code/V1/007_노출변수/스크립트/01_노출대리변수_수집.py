# -*- coding: utf-8 -*-
"""01 노출 대리변수 수집 — OSM Overpass (UA 헤더 + 미러 폴백)"""
from pathlib import Path
import time, requests, pandas as pd

OUT  = Path.home()/"dev/졸업논문/007_노출변수/결과"
BBOX = "34.85,128.70,35.45,129.35"

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
HEADERS = {
    "User-Agent": "busan-vci-research/1.0 (graduate thesis; contact: ls011031@donga.ac.kr)",
    "Accept": "application/json",
}

QUERIES = {
    "bus_stop": f'node["highway"="bus_stop"]({BBOX});',
    "poi":      f'node["shop"]({BBOX});\n  node["amenity"]({BBOX});',
    "subway":   f'node["railway"="subway_entrance"]({BBOX});\n  node["railway"="station"]({BBOX});',
}


def fetch(name, body):
    q = f"[out:json][timeout:300];\n(\n  {body}\n);\nout body;"
    for url in MIRRORS:
        for attempt in range(2):
            try:
                print(f"  [{name}] {url.split('/')[2]} (시도 {attempt+1})")
                r = requests.post(url, data={"data": q}, headers=HEADERS, timeout=600)
                if r.status_code in (429, 504):
                    print(f"    혼잡({r.status_code}) → 30초 대기"); time.sleep(30); continue
                r.raise_for_status()
                els = r.json()["elements"]
                df = pd.DataFrame([{"lon": e["lon"], "lat": e["lat"]}
                                   for e in els if "lon" in e])
                print(f"  [{name}] ✓ {len(df):,}건")
                return df
            except Exception as e:
                print(f"    실패: {type(e).__name__} {str(e)[:80]}")
                time.sleep(5)
    raise SystemExit(f"[{name}] 모든 미러 실패")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in QUERIES.items():
        f = OUT/f"01_{name}.csv"
        if f.exists() and len(pd.read_csv(f)) > 0:
            print(f"  [{name}] 캐시 사용 ({len(pd.read_csv(f)):,}건)")
            continue
        fetch(name, body).to_csv(f, index=False)
        print(f"  저장: {f.name}")
        time.sleep(8)
    print("\n완료")


if __name__ == "__main__":
    main()

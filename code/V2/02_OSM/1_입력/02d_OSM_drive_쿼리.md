# 02d OSM 차량 도로망 다운로드 기록

- 받은 날: 2026-11-30 (Overpass API, overpass-api.de)
- OSM 기준 시각: 2026-11-30T09:22:20Z / 영역 기준 2026-11-30T06:22:59Z
- 결과: node 111,434 / way 20,907 (파일 02d_OSM_drive_부산_20261130.json, 16.2MB)
- 범위: OSM 행정경계 부산광역시(admin_level=4) 안의 way
- 도로 필터: OSMnx network_type="drive" 필터와 같음 (OSMnx v2.0.0 osmnx/_overpass.py, settings.default_access)
  - Boeing, G. (2025). Topological Graph Simplification Solutions to the Street Intersection Miscount Problem. Transactions in GIS.

```
[out:json][timeout:900];
area["boundary"="administrative"]["admin_level"="4"]["name"="부산광역시"]->.a;
(way["highway"]["area"!~"yes"]["access"!~"private"]["highway"!~"abandoned|bridleway|bus_guideway|construction|corridor|cycleway|elevator|escalator|footway|no|path|pedestrian|planned|platform|proposed|raceway|razed|service|steps|track"]["motor_vehicle"!~"no"]["motorcar"!~"no"]["service"!~"alley|driveway|emergency_access|parking|parking_aisle|private"](area.a););
(._;>;);
out body;
```

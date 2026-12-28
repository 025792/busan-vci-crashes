# Visual complexity and traffic crashes at intersection approaches in Busan

Analysis code for:

> Cha, J., Kim, H.K. An Analysis of the Correlation between Visual Complexity and Traffic Crashes at Intersection Approaches: The Case of Four-Leg Intersections in Busan Metropolitan City. Manuscript in preparation.

The study relates the visual complexity index (VCI), the Shannon entropy of 11 static street view classes, to daytime crash counts on the approaches of four-leg intersections in Busan, Republic of Korea (2016-2025).

## What is included

- `code/`: the scripts used for the analysis, in their original folder layout. Script names and comments are in Korean. Comments that mentioned individuals were edited; the code itself was not changed.
- `code/V2/10_방법1/3_결과/` and `code/V2/15_방해요소VCI/3_결과/`: aggregated model estimates only (no approach-level or crash-level rows).

## What is not included

| Data | Reason | Where to get it |
|---|---|---|
| Crash records (TAAS) | Provided with approval; the authors cannot redistribute them | <https://taas.koroad.or.kr> |
| Google Street View images, panorama IDs, and values derived for single images | Subject to the terms of Google | Google Street View Static API |
| Manual image judgments and the trained classifier | Linked to single panoramas | Rebuilt by the scripts below |
| Standard node-link data (release of January 13, 2026) | Public | <https://www.its.go.kr/nodelink/nodelinkRef> |
| OpenStreetMap extract (November 30, 2026) | Public; query in `code/V2/02_OSM/1_입력/` | Overpass API |

The scripts therefore cannot be run from start to finish with this repository alone. They document the procedure and can be rerun by anyone who obtains the inputs.

## Pipeline

Paths are relative to `code/V2/` unless they start with `V1/`.

| Step | Script | Manuscript |
|---|---|---|
| 1. Intersections and legs from OpenStreetMap | `02_OSM/2_스크립트/02d_*.py` (uses functions in `02b_*.py`) | Study area |
| 2. Pairing with standard nodes | `03_표준노드링크/2_스크립트/03d_*.py`, `03e_*.py` | Road attributes |
| 3. Pilot round: image collection, review page, and segmentation | `09_GSV_신규교차로/2_스크립트/09*.py`; API helper in `V1/010_GSV_4지재수집/` | Image screening, VCI |
| 4. Approaches and image selection | `10_방법1/2_스크립트/10_M1_수집.py`, `10j`, `10k`, `10m` | Street view images |
| 5. Assignment of crashes to approaches | `10_방법1/2_스크립트/10b_*.py` | Crash data |
| 6. Automatic image screening | `10_방법1/2_스크립트/10i_*.py` (features, geometry, classifier) | Image screening |
| 7. Crash-level and approach-level tables | `10g_*.py`, `12b_*.py`; road attributes from `11_방법2/2_스크립트/11_M2_접근로.py` | Sample |
| 8. Models, outcome-dependent reference point | `10_방법1/2_스크립트/12_*.py` | Tables S1, S2, and S8 |
| 9. Models, common reference point (main) | `10_방법1/2_스크립트/13_측정위치_민감도.py` | Tables 2, S1, and S2 |
| 10. Additional checks | `15_추가분석_1203.py`; `15_방해요소VCI/2_스크립트/15*.py`; proxies in `V1/007_노출변수/` | Tables S3 to S5 |
| 11. Tables and figures | `13_논문작성/해외논문/분석/make_tables_figures.py` | All tables, Figs. 1 to 3 |

In steps 8 and 9, the option `--검수전` keeps the rejected images (the "unscreened" variants).

## Requirements

Python 3.14 with the packages in `requirements.txt`. Segmentation uses `facebook/mask2former-swin-base-IN21k-cityscapes-panoptic` from Hugging Face. Street view requests need your own key in the environment variable `GSV_API_KEY`; no key is stored here.

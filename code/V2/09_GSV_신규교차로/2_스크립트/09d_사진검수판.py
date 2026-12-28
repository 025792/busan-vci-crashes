# -*- coding: utf-8 -*-
"""
09d 사진 검수판: '교차로가 안 보이는 사진' 제외 판정 (12/1 확정 기준)
 ① 다른 층 ② 방향 다름 (Drost, 2011 내용 타당도) ③ 심한 가림 ④ 노출 이상 (Zhao & Suo, 2024)
출력: 3_결과/09_GSV_06_사진검수판.html → 판정 저장 시 '09_GSV_06_사진검수_판정.csv'
"""
import csv, json, sys
from pathlib import Path
from collections import defaultdict
RES = Path(__file__).resolve().parents[1] / "3_결과"
M1 = "--m1" in sys.argv   # 12/2 방법 1: 10_M1_03_선정.csv의 사진 중 06·07·08·10 판정이 없는 사진만
SELF = RES.parents[1] / "10_방법1" / "3_결과" / "10_M1_03_선정.csv" if M1 else RES / "09_GSV_03_선정.csv"
rows = [r for r in csv.DictReader(open(SELF, encoding="utf-8-sig")) if r["상태"] == "선정" and (RES / r["image"]).exists()]
info = defaultdict(lambda: {"n_acc": 0, "stop": 0})
for r in rows:
    d = info[r["image"]]; d.update(osm=r["osm_id"], leg=r["leg_id"], date=r["date"], hd=r["heading"])
    if r["기준"] == "사고": d["n_acc"] += 1
    else: d["stop"] = 1
NEW = "--new" in sys.argv   # 재선정 후: 1차 판정이 없는 사진만
NEW3 = "--new3" in sys.argv or M1   # 12/2 사고 배정 거리 제한 삭제 후: 06·07·08 판정이 없는 사진만
if NEW3: NEW = True
done = set()
if NEW:
    for f in ["09_GSV_06_사진검수_판정.csv", "09_GSV_07_저VCI_재검수.csv"] + (["09_GSV_08_재선정_검수_판정.csv"] if NEW3 else []) + (["09_GSV_10_추가_검수_판정.csv"] if M1 else []):
        if (RES / f).exists(): done |= {r["image"] for r in csv.DictReader(open(RES / f, encoding="utf-8-sig"))}
items = sorted(({"img": k, **v} for k, v in info.items() if k not in done), key=lambda d: (int(d["osm"]), d["leg"], d["img"]))
html = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>사진 검수</title>
<style>
body{font-family:-apple-system,"Apple SD Gothic Neo",sans-serif;margin:0;background:#f4f4f4}
header{position:sticky;top:0;background:#fff;padding:10px 16px;border-bottom:1px solid #ddd;z-index:5;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;padding:12px}
.t{background:#fff;border:3px solid #fff;border-radius:8px;padding:6px}.t.ng{border-color:#d33}.t img{width:100%;display:block;border-radius:4px}
.m{font-size:12px;color:#555;margin:4px 0}.b button{font-size:12px;margin:2px;padding:4px 6px;border:1px solid #bbb;border-radius:4px;background:#fafafa;cursor:pointer}
.b button.on{background:#d33;color:#fff;border-color:#d33}button.big{padding:6px 12px;font-size:14px;cursor:pointer}
.bar{width:220px;height:8px;background:#eee;border-radius:4px}.bar i{display:block;height:8px;background:#2a7;border-radius:4px}
.legend{font-size:12px;color:#444}
</style></head><body>
<header><b>사진 검수</b><span id="st"></span><div class="bar"><i id="pb"></i></div>
<button class="big" id="prev">← 이전</button><button class="big" id="next" style="background:#2563eb;color:#fff;border:0;border-radius:6px">이 페이지 확인 완료 → 다음 (Enter)</button>
<button class="big" id="un">미판정으로</button><button class="big" id="save">판정 CSV 저장</button>
<label class="big">불러오기 <input type="file" id="load" accept=".csv"></label>
<span class="legend">표시 안 한 사진 = 적합. 교차로(정지선·교차 도로)가 안 보일 때만 사유 선택: ① 다른 층 ② 방향 다름 ③ 심한 가림 ④ 노출 이상</span></header>
<div id="grid"></div>
<script>
const D=__DATA__, PER=20, KEY="__KEY__", R=["다른 층","방향 다름","심한 가림","노출 이상"];
let J={};try{J=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const sv=()=>{try{localStorage.setItem(KEY,JSON.stringify(J))}catch(e){}};
let page=0;const P=Math.ceil(D.length/PER);
function firstUn(){for(let p=0;p<P;p++){if(D.slice(p*PER,p*PER+PER).some(d=>!(d.img in J)))return p}return 0}
function draw(){const g=document.getElementById("grid");g.innerHTML="";
 D.slice(page*PER,page*PER+PER).forEach(d=>{const v=J[d.img],t=document.createElement("div");t.className="t"+(v&&v!=="적합"?" ng":"");
  t.innerHTML=`<img loading="lazy" src="${d.img}"><div class="m">교차로 ${d.osm} · 접근로 ${d.leg} · ${d.date} · ${d.n_acc?("사고 "+d.n_acc+"건"):""}${d.stop?(d.n_acc?" + ":"")+"정지선":""} · ${v||"미판정"}</div><div class="b">${R.map((r,i)=>`<button data-r="${r}" class="${v===r?"on":""}">${"①②③④"[i]} ${r}</button>`).join("")}</div>`;
  t.querySelectorAll("button").forEach(b=>b.onclick=()=>{J[d.img]=(J[d.img]===b.dataset.r?"적합":b.dataset.r);sv();draw()});g.appendChild(t)});
 const n=Object.keys(J).length;document.getElementById("st").textContent=`${page+1}/${P} 페이지 · 판정 ${n.toLocaleString()}/${D.length.toLocaleString()} · 제외 ${Object.values(J).filter(v=>v!=="적합").length}`;
 document.getElementById("pb").style.width=(n/D.length*100)+"%";window.scrollTo(0,0)}
function done(){D.slice(page*PER,page*PER+PER).forEach(d=>{if(!(d.img in J))J[d.img]="적합"});sv();if(page<P-1)page++;draw()}
document.getElementById("next").onclick=done;document.getElementById("prev").onclick=()=>{if(page>0)page--;draw()};
document.getElementById("un").onclick=()=>{page=firstUn();draw()};
document.addEventListener("keydown",e=>{if(e.key==="Enter")done()});
document.getElementById("save").onclick=()=>{const L=["image,osm_id,leg_id,판정"];D.forEach(d=>{if(d.img in J)L.push(`${d.img},${d.osm},${d.leg},${J[d.img]}`)});
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["﻿"+L.join("\n")],{type:"text/csv"}));a.download="__OUT__";a.click()};
document.getElementById("load").onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{t.replace(/^﻿/,"").split(/\r?\n/).slice(1).forEach(l=>{const c=l.split(",");if(c.length>=4)J[c[0]]=c[3]});sv();page=firstUn();draw()})};
page=firstUn();draw();
</script></body></html>"""
name, key, out = ("10_M1_검수판.html", "gsv10_m1_review", "10_M1_검수_판정.csv") if M1 else ("09_GSV_10_추가_검수판.html", "gsv09_review_v3", "09_GSV_10_추가_검수_판정.csv") if NEW3 else ("09_GSV_08_재선정_검수판.html", "gsv09_review_v2", "09_GSV_08_재선정_검수_판정.csv") if NEW else ("09_GSV_06_사진검수판.html", "gsv09_review_v1", "09_GSV_06_사진검수_판정.csv")
(RES / name).write_text(html.replace("__DATA__", json.dumps(items, ensure_ascii=False)).replace("__KEY__", key).replace("__OUT__", out), encoding="utf-8")
print(f"검수판: 사진 {len(items):,}장 (사고 기준 {sum(1 for d in items if d['n_acc']):,} / 정지선 기준 {sum(1 for d in items if d['stop']):,})")

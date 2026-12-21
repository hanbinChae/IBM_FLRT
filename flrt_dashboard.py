"""스냅샷, 변경 이력, 실행 상태로 정적 dashboard.html 을 생성합니다."""
import json
import re
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

EOS_SOON_DAYS = 180
NAMES = {"apar": "APAR(보안/HIPER)", "aix": "AIX 버전별 정보", "fw": "FW 버전별 정보"}

CSS = """
*{box-sizing:border-box}
body{font:13px/1.5 -apple-system,"Segoe UI",system-ui,sans-serif;margin:0;background:#f4f6f8;color:#1e293b}

/* 상단 글로벌 헤더 (IBM Carbon Navigation) */
.top-nav{background:#161616;color:#fff;height:48px;display:flex;align-items:center;padding:0 24px;gap:12px;user-select:none}
.top-nav .ibm-logo{display:flex;align-items:center}
.top-nav .nav-sep{color:#525252;font-weight:300}
.top-nav .nav-brand{font-size:14px;font-weight:600;color:#fff;letter-spacing:-0.2px}
.top-nav .nav-sub{font-size:12px;color:#a8a8a8;margin-left:4px}

/* 메인 컨테이너 */
main{max-width:1440px;margin:0 auto;padding:24px 28px 40px}

/* 페이지 헤더 & 유틸리티 바 */
.page-header{margin-bottom:20px}
.title-row{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.page-title{margin:0;font-size:22px;font-weight:700;color:#0f172a;letter-spacing:-0.4px}
.pill-badge{background:#e2e8f0;color:#475569;font-size:11px;font-weight:600;padding:3px 10px;border-radius:12px}

.meta-row{display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:1px solid #e2e8f0;font-size:12px;color:#64748b}
.meta-left{display:flex;align-items:center;gap:8px}
.meta-sep{color:#cbd5e1}
.meta-right{display:flex;align-items:center;gap:8px}
.btn-icon-text{background:#fff;border:1px solid #cbd5e1;border-radius:4px;padding:5px 10px;font:inherit;font-size:12px;font-weight:500;color:#334155;cursor:pointer;display:inline-flex;align-items:center;gap:5px;transition:all .15s}
.btn-icon-text:hover{background:#f8fafc;border-color:#94a3b8;color:#0f172a}
.btn-icon{background:#fff;border:1px solid #cbd5e1;border-radius:4px;width:30px;height:28px;padding:0;font:inherit;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;color:#475569;transition:all .15s}
.btn-icon:hover{background:#f8fafc;border-color:#94a3b8;color:#0f172a}

/* 통계 카드 섹션 (6개 그리드) */
.cards{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:20px}
@media(max-width:1200px){.cards{grid-template-columns:repeat(3,1fr)}}
@media(max-width:768px){.cards{grid-template-columns:repeat(2,1fr)}}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:6px;padding:14px 16px;position:relative;display:flex;flex-direction:column;justify-content:space-between;min-height:120px;box-shadow:0 1px 2px rgba(0,0,0,0.02)}
.card-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.card .l{color:#334155;font-size:12px;font-weight:600}
.card .v{font-size:26px;font-weight:700;color:#0f172a;line-height:1.2;margin-bottom:4px}
.card .s{font-size:11px;color:#64748b;line-height:1.4}
.card .s-bot{font-size:11px;color:#94a3b8;margin-top:4px}
.card.ok .v{color:#0f172a}
.card.eos-zero .v{color:#16a34a}
.badge-alert{background:#da1e28;color:#fff;width:16px;height:16px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:10px;font-weight:bold;cursor:pointer}
.card-indicator-line{position:absolute;bottom:0;left:0;right:0;height:4px;background:linear-gradient(90deg,#0f62fe 0%,#0f62fe 50%,#da1e28 50%,#da1e28 100%);border-radius:0 0 6px 6px;cursor:pointer}

/* 즉시 반응하는 CSS 툴팁 */
[data-tip]{position:relative}
[data-tip]::after{
  content:attr(data-tip);
  position:absolute;
  bottom:calc(100% + 6px);
  right:0;
  background:#0f172a;
  color:#f8fafc;
  font-size:11px;
  font-weight:500;
  padding:5px 9px;
  border-radius:5px;
  white-space:nowrap;
  opacity:0;
  visibility:hidden;
  transition:opacity .12s ease-in-out, visibility .12s ease-in-out;
  pointer-events:none;
  z-index:99;
  box-shadow:0 4px 10px rgba(0,0,0,0.18);
  line-height:1.3;
}
.card-indicator-line[data-tip]::after{
  left:50%;
  right:auto;
  transform:translateX(-50%);
  bottom:10px;
}
[data-tip]:hover::after{
  opacity:1;
  visibility:visible;
}
.pill-cnt{display:inline-block;background:#f1f5f9;color:#475569;font-size:11px;font-weight:500;padding:2px 8px;border-radius:10px;margin-top:4px}

/* 메인 섹션 & 테이블 */
section{background:#fff;border:1px solid #e2e8f0;border-radius:6px;margin-bottom:20px;overflow:hidden;box-shadow:0 1px 2px rgba(0,0,0,0.02)}
.sec-head{display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid #e2e8f0}
.sec-head>h2{margin:0;font-size:14px;font-weight:700;color:#0f172a}

.search-box{display:inline-flex;align-items:center;position:relative}
.search-box input{width:220px;height:32px;padding:6px 10px 6px 30px;border:none;border-bottom:1px solid #8d8d8d;border-radius:0;font:inherit;font-size:12.5px;background:#f4f4f4;color:#161616;outline:none;transition:all .15s}
.search-box input::placeholder{color:#6f6f6f;font-weight:400}
.search-box input:focus{background:#fff;outline:2px solid #0f62fe;outline-offset:-2px}
.search-box svg{position:absolute;left:9px;color:#525252;pointer-events:none}

.wrap{overflow:auto;max-height:560px;resize:vertical;min-height:80px}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th,td{text-align:left;padding:8px 14px;border-bottom:1px solid #f1f5f9;white-space:nowrap}
td{overflow:hidden;text-overflow:ellipsis;color:#334155}
th{position:sticky;top:0;background:#f1f5f9;color:#475569;font-weight:600;font-size:12px;z-index:1;cursor:pointer;user-select:none;overflow:hidden;text-overflow:ellipsis;border-bottom:1px solid #e2e8f0}
th:hover{background:#e2e8f0}
th[data-d=asc]::after{content:" \\25B2";color:#0f62fe;font-size:10px}
th[data-d=desc]::after{content:" \\25BC";color:#0f62fe;font-size:10px}
tr:hover td{background:#f8fafc}
td.mtm,td.wc{white-space:normal;word-break:break-word;min-width:0;line-height:1.45}
#pane-apar td{vertical-align:top}
.mscroll{display:block;max-height:130px;overflow-y:auto;padding-right:4px}
.mmore,.mless{font-size:11px;white-space:nowrap;color:#0f62fe;font-weight:500}
.rz{position:absolute;top:0;right:0;width:7px;height:100%;cursor:col-resize}
.rz:hover{background:rgba(15,98,254,.35)}

/* 태그 및 칩 스타일 */
.tag{display:inline-flex;align-items:center;gap:3px;padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600}
.tag-ic{font-size:10px;line-height:1}
.t-added,.t-ok{background:#dcfce7;color:#15803d}
.t-removed,.t-eos,.t-critical{background:#fee2e2;color:#b91c1c}
.t-changed,.t-soon,.t-medium{background:#fef3c7;color:#92400e}
.t-high{background:#ffedd5;color:#c2410c}
.t-low{background:#e0f2fe;color:#0369a1}

.chip{display:inline-block;background:#f1f5f9;border:1px solid #e2e8f0;color:#334155;font-size:11px;font-weight:500;padding:1px 6px;border-radius:4px;margin-left:4px;white-space:nowrap}

.empty{padding:16px;color:#64748b}
.bar{padding:10px 18px;border-bottom:1px solid #e2e8f0;display:flex;gap:8px;flex-wrap:wrap;align-items:center;background:#fff}
.bar .search-box input{width:320px}
.bar select{height:32px;padding:4px 10px;border:none;border-bottom:1px solid #8d8d8d;border-radius:0;font:inherit;font-size:12.5px;background:#f4f4f4;color:#161616;outline:none}
.bar select:focus{background:#fff;outline:2px solid #0f62fe;outline-offset:-2px}
.bar .cnt{color:#64748b;font-size:12px;margin-left:auto;font-weight:500}

/* AIX efix 3단 매트릭스 버튼 레이아웃 */
.step-matrix{padding:12px 18px;background:#f8fafc;border-bottom:1px solid #e2e8f0;display:flex;flex-direction:column;gap:8px}
.step-row{display:flex;align-items:center;gap:12px}
.step-lbl{width:145px;flex-shrink:0;font-size:11.5px;font-weight:700;color:#475569;user-select:none;letter-spacing:-0.2px}
.step-btns{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.btn-chip{background:#fff;border:1px solid #cbd5e1;border-radius:4px;padding:4px 12px;font:inherit;font-size:12px;font-weight:500;color:#334155;cursor:pointer;transition:all .15s;display:inline-flex;align-items:center;gap:6px;user-select:none}
.btn-chip:hover{border-color:#0f62fe;background:#f0f6ff;color:#0f62fe}
.btn-chip.on{background:#0f62fe;border-color:#0f62fe;color:#fff;font-weight:600;box-shadow:0 1px 2px rgba(15,98,254,0.2)}
.btn-chip.on .badge-cnt{background:rgba(255,255,255,0.25);color:#fff}
.btn-chip .badge-cnt{background:#f1f5f9;color:#64748b;font-size:11px;padding:1px 5px;border-radius:8px;font-weight:600}
.step-empty-hint{font-size:12px;color:#94a3b8;font-style:italic}

.lv-result-bar{padding:10px 18px;border-bottom:1px solid #e2e8f0;display:flex;gap:10px;flex-wrap:wrap;align-items:center;background:#fff}
.lv-breadcrumb{display:inline-flex;align-items:center;height:32px;background:#f4f4f4;border:none;border-bottom:1px solid #8d8d8d;border-radius:0;padding:0 12px;font-size:12.5px;color:#161616;user-select:none}
.lv-breadcrumb .bc-path{display:inline-flex;align-items:center;gap:6px;font-weight:500}
.lv-breadcrumb .bc-arr{color:#8d8d8d;font-size:13px;line-height:1}
.lv-breadcrumb .bc-seg{color:#161616}
.lv-breadcrumb .bc-hl{color:#0f62fe;font-weight:700}
.lv-breadcrumb .bc-code{color:#525252;font-size:11.5px;font-family:Consolas,monospace}

.lv-result-bar .search-box input{width:220px}
.lv-result-bar select{height:32px;padding:4px 10px;border:none;border-bottom:1px solid #8d8d8d;border-radius:0;font:inherit;font-size:12.5px;background:#f4f4f4;color:#161616;outline:none;transition:all .15s}
.lv-result-bar select:focus{background:#fff;outline:2px solid #0f62fe;outline-offset:-2px}
.lv-result-bar .cnt{color:#475569;font-size:12px;margin-left:auto;font-weight:500}

.lv-efix-box{padding:12px 18px;background:#f8fafc;border-top:1px solid #e2e8f0}
.lv-efix-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.lv-efix-title{color:#475569;font-size:12px;font-weight:600;display:inline-flex;align-items:center;gap:6px}
.btn-copy-efix{background:#fff;border:1px solid #cbd5e1;border-radius:4px;padding:3px 10px;font:inherit;font-size:11px;font-weight:500;color:#334155;cursor:pointer;transition:all .15s}
.btn-copy-efix:hover{background:#f1f5f9;border-color:#94a3b8;color:#0f172a}
#lv-ta{width:100%;height:110px;font:12px/1.45 Consolas,"Courier New",monospace;background:#fff;color:#0f172a;border:1px solid #cbd5e1;border-radius:4px;padding:8px 10px;outline:none;resize:vertical}
#lv-ta:focus{border-color:#0f62fe}

/* 탭 버튼 */
.tabs{display:flex;gap:2px;padding:4px 18px 0;border-bottom:1px solid #e2e8f0;background:#fff}
.tabs button{border:0;background:none;padding:10px 16px;font:inherit;font-size:13px;color:#64748b;cursor:pointer;border-bottom:2px solid transparent;font-weight:500;transition:all .15s}
.tabs button:hover{color:#0f172a}
.tabs button.on{border-color:#0f62fe;color:#0f62fe;font-weight:600}

.err{color:#b91c1c;background:#fef2f2}
a{color:#0f62fe;text-decoration:none;font-weight:500}
a:hover{text-decoration:underline}
"""

JS = """
function show(p){
  document.querySelectorAll('.pane').forEach(e=>e.style.display=e.id==='pane-'+p?'':'none');
  document.querySelectorAll('.tabs button').forEach(b=>b.classList.toggle('on',b.dataset.p===p));
  const af=document.getElementById('apar-filters');
  if(af)af.style.display=p==='apar'?'contents':'none';
  const ff=document.getElementById('fw-filters');
  if(ff)ff.style.display=p==='fw'?'contents':'none';
  initAll();
  filt();
}

function initTable(w){
  const t=w.querySelector('table');
  if(w.dataset.rz||!t||!w.offsetParent)return;
  w.dataset.rz='1';
  const ths=Array.from(t.querySelectorAll('th'));
  const ws=ths.map(h=>h.getBoundingClientRect().width);
  t.style.tableLayout='fixed';
  ths.forEach((h,i)=>{h.style.width=ws[i]+'px'});
  t.style.width=ws.reduce((a,b)=>a+b,0)+'px';
  w.style.height=Math.min(w.scrollHeight,560)+'px';
  w.style.maxHeight='none';
  ths.forEach(h=>{
    const g=document.createElement('span');
    g.className='rz';
    g.addEventListener('click',e=>e.stopPropagation());
    g.addEventListener('pointerdown',e=>{
      e.preventDefault();e.stopPropagation();
      const x0=e.clientX,w0=h.getBoundingClientRect().width,t0=parseFloat(t.style.width);
      const mv=ev=>{const nw=Math.max(40,w0+ev.clientX-x0);h.style.width=nw+'px';t.style.width=(t0+nw-w0)+'px'};
      const up=()=>{document.removeEventListener('pointermove',mv);document.removeEventListener('pointerup',up)};
      document.addEventListener('pointermove',mv);
      document.addEventListener('pointerup',up);
    });
    h.appendChild(g);
  });
}
function initAll(){document.querySelectorAll('.wrap').forEach(initTable)}

function filt(){
  const q=document.getElementById('q').value.toLowerCase();
  const g=id=>{const e=document.getElementById(id);return e?e.value:''};
  const sev=g('f-sev'),prod=g('f-prod'),typ=g('f-type'),chip=g('f-chip');
  let shown=0,total=0;
  document.querySelectorAll('.pane').forEach(p=>{
    if(p.style.display==='none')return;
    p.querySelectorAll('tbody tr').forEach(r=>{
      const d=r.dataset;
      let ok=(d.s||r.textContent).toLowerCase().includes(q);
      if(ok&&d.sev!==undefined){
        if(sev&&!sev.split(',').includes(d.sev))ok=false;
        if(prod&&d.prod!==prod)ok=false;
        if(typ&&d.type!==typ)ok=false;
      }
      if(ok&&d.chip!==undefined){
        if(chip&&d.chip!==chip)ok=false;
      }
      r.style.display=ok?'':'none';
      total++;if(ok)shown++;
    });
  });
  const c=document.getElementById('cnt');
  if(c)c.textContent=shown+' / '+total+'건';
}

function filtHist(){
  const q=(document.getElementById('hist-q')?.value||'').toLowerCase();
  document.querySelectorAll('#hist-table tbody tr').forEach(r=>{
    r.style.display=r.textContent.toLowerCase().includes(q)?'':'none';
  });
}

function sortBy(th){
  const t=th.closest('table'),i=th.cellIndex,asc=th.dataset.d!=='asc';
  t.querySelectorAll('th').forEach(h=>h.removeAttribute('data-d'));
  th.dataset.d=asc?'asc':'desc';
  const tb=t.tBodies[0],rows=Array.from(tb.rows);
  const val=r=>{const c=r.cells[i];return c.dataset.v!==undefined?c.dataset.v:c.textContent.trim()};
  rows.sort((a,b)=>{
    const x=val(a),y=val(b);
    if(x===y)return 0;
    if(x==='')return 1;
    if(y==='')return -1;
    return (asc?1:-1)*x.localeCompare(y,undefined,{numeric:true});
  });
  rows.forEach(r=>tb.appendChild(r));
}

function exportCSV(){
  const activePane=Array.from(document.querySelectorAll('.pane')).find(p=>p.style.display!=='none')||document.querySelector('#hist-table')?.closest('.wrap');
  const table=activePane?activePane.querySelector('table'):document.querySelector('table');
  if(!table)return;
  const rows=Array.from(table.querySelectorAll('tr')).filter(r=>r.style.display!=='none');
  const csv=rows.map(r=>Array.from(r.querySelectorAll('th,td')).map(c=>'"'+c.innerText.replace(/"/g,'""').trim()+'"').join(',')).join('\\r\\n');
  const blob=new Blob(['\\uFEFF'+csv],{type:'text/csv;charset=utf-8;'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download='flrt_export_'+new Date().toISOString().slice(0,10)+'.csv';
  a.click();
}

document.querySelectorAll('th').forEach(th=>th.addEventListener('click',()=>sortBy(th)));
document.addEventListener('click',e=>{
  const a=e.target.closest('.mmore,.mless');
  if(!a)return;
  e.preventDefault();
  const c=a.closest('td'),open=a.classList.contains('mmore');
  c.querySelector('.mshort').hidden=open;
  c.querySelector('.mfull').hidden=!open;
});
initAll();
filt();
"""

LEVEL_JS = """
(function(){
const D=__DATA__;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ok=u=>typeof u==='string'&&/^(https?|ftp):\\/\\//.test(u);
const $=id=>document.getElementById(id);

const SP_RE=/^\\d{4}-\\d{2}-\\d{2}$/;
const allSps=Array.from(new Set(D.flatMap(r=>r.v.filter(v=>SP_RE.test(v))))).sort((a,b)=>b.localeCompare(a,undefined,{numeric:true}));

const VER_MAP={
  '7300':'AIX 7.3',
  '7200':'AIX 7.2',
  '7100':'AIX 7.1',
  '6100':'AIX 6.1',
  '5300':'AIX 5.3'
};

const tree={};
allSps.forEach(sp=>{
  const ver=sp.slice(0,4);
  const tl=sp.slice(0,7);
  if(!tree[ver])tree[ver]={label:VER_MAP[ver]||('AIX '+ver),tls:{}};
  if(!tree[ver].tls[tl])tree[ver].tls[tl]=[];
  tree[ver].tls[tl].push(sp);
});

const hit=(r,l)=>{
  if(r.v.some(v=>v===l||v.startsWith(l+'-')))return true;
  const tl=l.slice(0,7);
  if(!r.v.includes(tl)||r.v.some(v=>v.length>7&&v.startsWith(tl+'-')))return false;
  return !(SP_RE.test(r.x)&&r.x.slice(0,7)===tl&&l>=r.x);
};

const COLS=[['발행일',r=>r.i],['구분',r=>r.t],['APAR / CVE',r=>r.n],['심각도',r=>r.c],['요약',r=>r.a],
  ['efix 파일',r=>r.f.join(' ')],['재부팅',r=>r.r],['fixedIn',r=>r.x],['다운로드',r=>ok(r.d)?'1':'']];

const matrix=$('lv-matrix'),out=$('lv-out');
const pathBadge=$('lv-path-badge'),sum=$('lv-sum'),ctl=$('lv-ctl');

if(!matrix)return;

out.innerHTML='<div style="overflow:auto;max-height:520px"><table><thead><tr>'
  +COLS.map((c,i)=>'<th id="lv-h'+i+'" data-i="'+i+'">'+c[0]+'</th>').join('')
  +'</tr></thead><tbody id="lv-tb"></tbody></table></div>'
  +'<div class="lv-efix-box">'
  +'<div class="lv-efix-head"><span class="lv-efix-title"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg> efix 파일 목록 (현재 필터 기준, 중복 제거)</span>'
  +'<button class="btn-copy-efix" onclick="copyEfixList()" id="btn-copy-efix">목록 복사</button></div>'
  +'<textarea id="lv-ta" readonly onfocus="this.select()"></textarea></div>';

const verKeys=Object.keys(tree).sort().reverse();
let curVer=verKeys[0]||'7300';
let curTl=Object.keys(tree[curVer]?.tls||{}).sort().reverse()[0]||'';
let curSp=tree[curVer]?.tls[curTl]?.[0]||'';
let cur=null,sk=0,sd='desc';
const empty=v=>v===''||v==null||v==='null';

function renderMatrix(){
  // 1행: 버전 버튼들
  const verBtns=verKeys.map(v=>{
    const on=v===curVer?' on':'';
    return `<button class="btn-chip${on}" onclick="pickVer('${v}')">${tree[v].label}</button>`;
  }).join('');

  // 2행: TL 버튼들
  let tlBtns='';
  if(curVer&&tree[curVer]){
    const tls=Object.keys(tree[curVer].tls).sort().reverse();
    tlBtns=tls.map(t=>{
      const on=t===curTl?' on':'';
      const cnt=tree[curVer].tls[t].length;
      return `<button class="btn-chip${on}" onclick="pickTl('${t}')">TL ${t.slice(5)} <span class="badge-cnt">${cnt}</span></button>`;
    }).join('');
  }else{
    tlBtns='<span class="step-empty-hint">버전을 먼저 선택하세요</span>';
  }

  // 3행: SP 버튼들
  let spBtns='';
  if(curVer&&curTl&&tree[curVer]?.tls[curTl]){
    const sps=tree[curVer].tls[curTl];
    spBtns=sps.map(s=>{
      const on=s===curSp?' on':'';
      return `<button class="btn-chip${on}" onclick="pickSp('${s}')">SP ${s.slice(8)}</button>`;
    }).join('');
  }else{
    spBtns='<span class="step-empty-hint">TL을 먼저 선택하세요</span>';
  }

  matrix.innerHTML=`
    <div class="step-row"><span class="step-lbl">AIX 버전</span><div class="step-btns">${verBtns}</div></div>
    <div class="step-row"><span class="step-lbl">Technology Level (TL)</span><div class="step-btns">${tlBtns}</div></div>
    <div class="step-row"><span class="step-lbl">Service Pack (SP)</span><div class="step-btns">${spBtns}</div></div>
  `;
}

window.pickVer=function(v){
  curVer=v;
  const tls=Object.keys(tree[v]?.tls||{}).sort().reverse();
  curTl=tls[0]||'';
  curSp=tree[v]?.tls[curTl]?.[0]||'';
  renderMatrix();
  if(curSp)showResult(curSp);
};

window.pickTl=function(tl){
  curTl=tl;
  curSp=tree[curVer]?.tls[tl]?.[0]||'';
  renderMatrix();
  if(curSp)showResult(curSp);
};

window.pickSp=function(sp){
  curSp=sp;
  renderMatrix();
  showResult(sp);
};

window.copyEfixList=function(){
  const ta=$('lv-ta');
  if(!ta||!ta.value)return;
  navigator.clipboard.writeText(ta.value).then(()=>{
    const btn=$('btn-copy-efix');
    if(btn){
      const orig=btn.textContent;
      btn.textContent='복사 완료!';
      btn.style.color='#15803d';
      btn.style.borderColor='#86efac';
      setTimeout(()=>{btn.textContent=orig;btn.style.color='';btn.style.borderColor='';},1800);
    }
  });
};

function showResult(v){
  cur={l:v,rows:D.filter(r=>hit(r,v)).sort((a,b)=>b.i.localeCompare(a.i))};
  const tlNum=curTl?curTl.slice(5):'';
  const spNum=v.slice(8);
  if(pathBadge){
    pathBadge.innerHTML=`<span class="bc-path"><span class="bc-seg">${tree[curVer]?.label||curVer}</span><span class="bc-arr">&rsaquo;</span><span class="bc-seg">TL ${tlNum}</span><span class="bc-arr">&rsaquo;</span><span class="bc-hl">SP ${spNum}</span><span class="bc-code">(${v})</span></span>`;
  }
  ctl.style.display='contents';
  out.style.display='';
  view();
}

function view(){
  if(!cur)return;
  const toks=$('lv-q').value.toLowerCase().split(/\\s+/).filter(Boolean);
  const sev=$('lv-sev').value,reb=$('lv-reb').value,typ=$('lv-typ').value;
  let rs=cur.rows.filter(r=>{
    if(toks.length){const s=(r.n+' '+r.k+' '+r.a+' '+r.f.join(' ')+' '+r.x).toLowerCase();if(!toks.every(t=>s.includes(t)))return false}
    if(sev&&!sev.split(',').includes(r.s))return false;
    if(reb&&r.r!==reb)return false;
    if(typ&&r.t!==typ)return false;
    return true;
  });
  const f=COLS[sk][1],m=sd==='asc'?1:-1;
  rs=rs.slice().sort((a,b)=>{
    const x=f(a),y=f(b),ex=empty(x),ey=empty(y);
    if(ex||ey)return ex&&ey?0:ex?1:-1;
    const c=typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y),undefined,{numeric:true});
    return m*c;
  });
  const fx=Array.from(new Set(rs.flatMap(r=>r.f)));
  sum.textContent='APAR '+rs.length+' / '+cur.rows.length+'건 · efix 파일 '+fx.length+'개 · 재부팅 필요 '+rs.filter(r=>r.r==='yes').length+'건';
  $('lv-tb').innerHTML=rs.length?rs.map(r=>{
    const d=r.i.length===8?r.i.slice(0,4)+'-'+r.i.slice(4,6)+'-'+r.i.slice(6):r.i;
    const apar=ok(r.b)?'<a href="'+esc(r.b)+'" target="_blank" rel="noopener">'+esc(r.n)+'</a>':esc(r.n);
    const dl=ok(r.d)?'<a href="'+esc(r.d)+'" target="_blank" rel="noopener">다운로드</a>':esc(r.d&&r.d!=='null'?r.d:'');
    const sv=r.s?'<span class="tag t-'+r.s+'">'+r.c.toFixed(1)+' '+r.s+'</span>':'';
    return '<tr><td>'+esc(d)+'</td><td>'+esc(r.t)+'</td><td>'+apar+'</td><td>'+sv+'</td><td style="white-space:normal;min-width:260px">'+esc(r.a)
      +'</td><td style="white-space:normal;word-break:break-all;min-width:240px">'+r.f.map(esc).join('<br>')+'</td><td>'+esc(r.r)+'</td><td>'+esc(r.x)+'</td><td>'+dl+'</td></tr>';
  }).join(''):'<tr><td colspan="'+COLS.length+'" style="color:#64748b">조건에 맞는 APAR가 없습니다</td></tr>';
  $('lv-ta').value=fx.join('\\n');
  COLS.forEach((c,i)=>{const h=$('lv-h'+i);if(i===sk)h.setAttribute('data-d',sd);else h.removeAttribute('data-d')});
}

['lv-q','lv-sev','lv-reb','lv-typ'].forEach(id=>{const e=$(id);if(e){e.addEventListener('input',view);e.addEventListener('change',view);}});
out.addEventListener('click',e=>{
  const th=e.target.closest('th[data-i]');
  if(!th)return;
  const i=+th.dataset.i;
  if(i===sk)sd=sd==='asc'?'desc':'asc';else{sk=i;sd='asc'}
  view();
});

renderMatrix();
if(curSp)showResult(curSp);
})();
"""

FAVICON = ("data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 24 24%22%3E%3Cpath fill=%22%230f62fe%22 d=%22"
           "M0 16.144h4.667v.668H0zM0 14.862h4.667v.67H0zM1.33 13.583h2.003v.671H1.33zM1.33 12.305h2.003v.67H1.33zM1.33 11.025h2.003v.671H1.33zM1.33 9.744h2.003v.671H1.33zM0 8.466h4.667v.67H0zM0 7.187h4.667v.67H0z"
           "M5.332 15.532h7.177c.12-.206.212-.433.267-.67H5.333v.67zM11.95 12.305H6.667v.67h5.843a2.67 2.67 0 00-.558-.67zM6.666 11.025v.671h5.285c.223-.188.41-.414.559-.671H6.666zM12.509 8.466H5.332v.67h7.443a2.891 2.891 0 00-.266-.67zM10.303 7.187H5.332v.67h6.685a2.522 2.522 0 00-1.714-.67z"
           "M6.666 9.744h2v.671h-2zM10.667 10.415h2.092c.059-.214.09-.44.09-.671h-2.182v.671zM6.666 13.583h1.999v.671h-2zM10.667 13.583v.671h2.182c0-.23-.031-.457-.09-.671h-2.092zM5.332 16.807l4.97.007c.667 0 1.268-.257 1.717-.67H5.332v.663z"
           "M13.334 16.144h3.332v.668h-3.332zM13.334 14.862h3.332v.67h-3.332zM14.665 13.583h2v.671h-2zM14.665 12.305h2v.67h-2zM17.594 8.466h-4.26v.67h4.49zM17.152 7.187h-3.818v.669h4.048z"
           "M20.665 16.144H24v.668h-3.335zM20.665 14.862H24v.67h-3.335zM20.665 13.583h2v.671h-2zM20.665 12.305h2v.67h-2zM20.665 11.696h2v-.671h-3.811l-.188.542-.188-.542H14.665v.671h2v-.616l.213.616h3.575l.212-.616z"
           "M22.666 9.744h-3.37l-.23.671h3.6zM20.183 7.187l-.231.669H24v-.669zM18.666 16.807l.23-.663h-.461zM18.224 15.532h.884l.238-.67h-1.357zM17.775 14.254h1.782l.235-.671h-2.253z"
           "M17.327 12.975h2.679l.229-.67h-3.138zM14.665 10.415h3.602l-.231-.671h-3.371zM19.51 9.136H24v-.67h-4.262z"
           "%22/%3E%3C/svg%3E")

IBM_LOGO_SVG = (
    '<svg class="ibm-logo" width="46" height="20" viewBox="0 6.5 24 11" fill="#ffffff" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M0 16.144h4.667v.668H0zM0 14.862h4.667v.67H0zM1.33 13.583h2.003v.671H1.33zM1.33 12.305h2.003v.67H1.33zM1.33 11.025h2.003v.671H1.33zM1.33 9.744h2.003v.671H1.33zM0 8.466h4.667v.67H0zM0 7.187h4.667v.67H0zM5.332 15.532h7.177c.12-.206.212-.433.267-.67H5.333v.67zM11.95 12.305H6.667v.67h5.843a2.67 2.67 0 00-.558-.67zM6.666 11.025v.671h5.285c.223-.188.41-.414.559-.671H6.666zM12.509 8.466H5.332v.67h7.443a2.891 2.891 0 00-.266-.67zM10.303 7.187H5.332v.67h6.685a2.522 2.522 0 00-1.714-.67zM6.666 9.744h2v.671h-2zM10.667 10.415h2.092c.059-.214.09-.44.09-.671h-2.182v.671zM6.666 13.583h1.999v.671h-2zM10.667 13.583v.671h2.182c0-.23-.031-.457-.09-.671h-2.092zM5.332 16.807l4.97.007c.667 0 1.268-.257 1.717-.67H5.332v.663zM13.334 16.144h3.332v.668h-3.332zM13.334 14.862h3.332v.67h-3.332zM14.665 13.583h2v.671h-2zM14.665 12.305h2v.67h-2zM17.594 8.466h-4.26v.67h4.49zM17.152 7.187h-3.818v.669h4.048zM20.665 16.144H24v.668h-3.335zM20.665 14.862H24v.67h-3.335zM20.665 13.583h2v.671h-2zM20.665 12.305h2v.67h-2zM20.665 11.696h2v-.671h-3.811l-.188.542-.188-.542H14.665v.671h2v-.616l.213.616h3.575l.212-.616zM22.666 9.744h-3.37l-.23.671h3.6zM20.183 7.187l-.231.669H24v-.669zM18.666 16.807l.23-.663h-.461zM18.224 15.532h.884l.238-.67h-1.357zM17.775 14.254h1.782l.235-.671h-2.253zM17.327 12.975h2.679l.229-.67h-3.138zM14.665 10.415h3.602l-.231-.671h-3.371zM19.51 9.136H24v-.67h-4.262z"/>'
    '</svg>'
)

_SCORE = re.compile(r"^(?:.*:)?(\d+(?:\.\d+)?)$")


def cvss_max(row):
    best = None
    for c in row.get("cvss") or []:
        m = _SCORE.match(str(c).strip())
        if m:
            s = float(m.group(1))
            if s <= 10 and (best is None or s > best):
                best = s
    return best


def severity(score):
    if score is None:
        return ""
    if score >= 9:
        return "critical"
    if score >= 7:
        return "high"
    if score >= 4:
        return "medium"
    return "low"


def _parse(s):
    try:
        return datetime.strptime(s, "%Y.%m.%d").date()
    except (ValueError, TypeError):
        return None


def _eos_tag(eosps, today):
    d = _parse(eosps)
    if not d:
        return '<span class="tag t-soon">EoS 미정</span>' if eosps == "NA" else ""
    left = (d - today).days
    if left < 0:
        return '<span class="tag t-eos">EoS</span>'
    if left <= EOS_SOON_DAYS:
        return f'<span class="tag t-soon">EoS D-{left}</span>'
    return '<span class="tag t-ok">Service</span>'


DESC = " data-d='desc'"
URL_OF = {"input": "inputurl", "update": "updateurl", "upgrade": "upgradeurl"}


def _ok(url):
    return isinstance(url, str) and url.startswith(("http://", "https://", "ftp://"))


def _a(url, text):
    if text and _ok(url):
        return f"<a href=\"{escape(url)}\" target=\"_blank\" rel=\"noopener\">{escape(text)}</a>"
    return escape(text or "")


MTM_SHOW = 3


def _hist_key_cell(h):
    items = h.get("items") or []
    if len(items) <= 1:
        return f"<td>{escape(h['key'])}</td>"
    full = ", ".join(items)
    return (f"<td class='mtm' data-v=\"{escape(h['key'])}\"><span class='mshort'>{escape(items[0])} "
            f"<a href='#' class='mmore' title=\"클릭하면 전체 {len(items)}건 표시\">외 {len(items) - 1}건</a></span>"
            f"<span class='mfull' hidden><span class='mscroll'>{escape(full)}</span>"
            f"<a href='#' class='mless'>접기</a></span></td>")


def _hist_detail_cell(detail_str):
    """'summary | fixedIn=... | reboot=... | CVSS max=...' 형태를 텍스트 + 칩으로 분리 렌더링."""
    if " | " not in detail_str:
        return f"<td>{escape(detail_str)}</td>"
    parts = detail_str.split(" | ")
    first = escape(parts[0])
    chips = "".join(f"<span class='chip'>{escape(p)}</span>" for p in parts[1:] if p.strip())
    return f"<td class='wc'>{first}{chips}</td>"


def _list_cell(items, suffix="개"):
    items = [str(x).strip() for x in items if str(x).strip()]
    if not items:
        return "<td></td>"
    full = ", ".join(items)
    shown = ", ".join(items[:MTM_SHOW])
    if len(items) <= MTM_SHOW:
        return f"<td class='mtm' data-v=\"{escape(full)}\">{escape(shown)}</td>"
    more = len(items) - MTM_SHOW
    return (f"<td class='mtm' data-v=\"{escape(full)}\"><span class='mshort'>{escape(shown)} "
            f"<a href='#' class='mmore' title=\"클릭하면 전체 {len(items)}개 표시\">외 {more}{suffix}</a></span>"
            f"<span class='mfull' hidden><span class='mscroll'>{escape(full)}</span>"
            f"<a href='#' class='mless'>접기</a></span></td>")


def _mtm_cell(value):
    return _list_cell((value or "").split(","))


def _fw_chip(input_code):
    c = str(input_code or "").upper()
    if any(c.startswith(p) for p in ("ML10", "MM10", "MH10", "OB11", "OF11", "OK11")):
        return "power10"
    if any(c.startswith(p) for p in ("VL9", "VM9", "VH9", "OP9")):
        return "power9"
    if any(c.startswith(p) for p in ("SV8", "SC8", "OP8")):
        return "power8"
    if any(c.startswith(p) for p in ("AL7", "AM7", "AH7", "AF7", "AA7", "AS7")):
        return "power7"
    if any(c.startswith(p) for p in ("EL3", "EM3", "EH3", "ES3", "EA3")):
        return "power6"
    if any(c.startswith(p) for p in ("SF2", "MB2")):
        return "power5"
    return ""


def _table(product, rows, cols, today):
    head = "".join(f"<th{DESC if c == 'ga' else ''}>{escape(c)}</th>" for c in cols) + "<th>Service 상태</th>"
    body = []
    for r in rows:
        tds = "".join(
            _mtm_cell(r.get(c)) if c == "mtm" else
            f"<td>{_a(r.get(URL_OF[c]), str(r.get(c, ''))) if c in URL_OF else escape(str(r.get(c, '')))}</td>"
            for c in cols)
        chip_attr = f" data-chip=\"{_fw_chip(r.get('input'))}\"" if product == "fw" else ""
        body.append(f"<tr{chip_attr}>{tds}<td data-v=\"{escape(r.get('eosps', ''))}\">{_eos_tag(r.get('eosps'), today)}</td></tr>")
    return f"<div class='wrap'><table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"


APAR_W = {"발행일": 92, "제품": 58, "구분": 58, "APAR / CVE": 140, "요약": 300, "CVSS": 108,
          "fixedIn": 120, "재부팅": 66, "대상 버전": 210, "권고문": 66, "다운로드": 118}


def _apar_table(rows):
    heads = ["발행일", "제품", "구분", "APAR / CVE", "요약", "CVSS", "fixedIn", "재부팅", "대상 버전", "권고문", "다운로드"]
    body = []
    for r in rows:
        score = cvss_max(r)
        sev = severity(score)
        vers = r.get("versions") or []
        issued = r.get("issued", "")
        issued_txt = f"{issued[:4]}-{issued[4:6]}-{issued[6:]}" if len(issued) == 8 else issued
        abstract = r.get("apAbstract", "")
        bu, du = r.get("bulletinUrl"), r.get("downloadUrl")
        bulletin = _a(bu, "보기") if _ok(bu) else ""
        if _ok(du):
            download = _a(du, "다운로드 URL")
        elif du not in (None, "", "null"):
            download = escape(str(du))
        else:
            download = ""
        cvss_cell = (f"<td data-v=\"{score:04.1f}\"><span class=\"tag t-{sev}\">{score:.1f} {sev.capitalize()}</span></td>"
                     if score is not None else "<td data-v=\"\"></td>")
        search = " ".join([r.get("aparNo", ""), *(r.get("aparNoSet") or []), abstract, *vers,
                           *(r.get("cvss") or []), r.get("fixedIn", "")])
        body.append(
            f"<tr data-sev=\"{sev}\" data-prod=\"{escape(r.get('product', ''))}\" data-type=\"{escape(r.get('type', ''))}\""
            f" data-s=\"{escape(search)}\">"
            f"<td>{escape(issued_txt)}</td><td>{escape(r.get('product', ''))}</td><td>{escape(r.get('type', ''))}</td>"
            f"<td>{_a(r.get('bulletinUrl'), r.get('aparNo', ''))}</td>"
            f"<td class='wc'>{escape(abstract)}</td>"
            f"{cvss_cell}<td class='wc'>{escape(r.get('fixedIn', ''))}</td><td>{escape(r.get('reboot', ''))}</td>"
            f"{_list_cell(vers, '')}"
            f"<td data-v=\"{'1' if bulletin.startswith('<a') else ''}\">{bulletin}</td>"
            f"<td data-v=\"{'1' if download.startswith('<a') else ''}\">{download}</td></tr>")
    head = "".join(f"<th{DESC if h == '발행일' else ''} style='width:{APAR_W[h]}px'>{h}</th>" for h in heads)
    return f"<div class='wrap'><table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"


def _level_data(rows):
    lvl = re.compile(r"^\d{4}-\d{2}(-\d{2})?(-\d{4})?$")
    out = []
    for r in rows:
        if r.get("product") != "aix":
            continue
        vers = [v for v in r.get("versions") or [] if lvl.match(v)]
        if not vers:
            continue
        score = cvss_max(r)
        out.append({"v": vers, "i": r.get("issued", ""), "t": r.get("type", ""), "n": r.get("aparNo", ""),
                    "a": r.get("apAbstract", ""), "k": " ".join(r.get("aparNoSet") or []),
                    "f": r.get("ifixes") or [], "r": r.get("reboot", ""),
                    "x": r.get("fixedIn", ""), "b": r.get("bulletinUrl"), "d": r.get("downloadUrl"),
                    "c": score, "s": severity(score)})
    return out


def _load(path, default):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default


def _sorted_rows(product, rows):
    if product == "apar":
        return sorted(rows, key=lambda r: r.get("issued", ""), reverse=True)
    return sorted(rows, key=lambda r: (r.get("ga", ""), r.get("input", "")), reverse=True)


def render(base_dir, cfg, state, history):
    today = date.today()
    products = cfg.get("products", ["apar", "aix", "fw"])
    snap_dir = base_dir / cfg.get("snapshot_dir", "snapshots")
    data = {p: _sorted_rows(p, _load(snap_dir / f"{p}.json", {}).values()) for p in products}

    # 요약 카드 구성
    cards = []

    # 1. APAR (보안/HIPER)
    st_apar = state.get("apar", {})
    apar_rows = data.get("apar", [])
    apar_cnt = len(apar_rows)
    apar_last = st_apar.get("last_check", "-")

    sec_cnt = sum(1 for r in apar_rows if r.get("type") == "sec")
    hiper_cnt = sum(1 for r in apar_rows if r.get("type") == "hiper")
    total_typed = sec_cnt + hiper_cnt or 1
    sec_pct = round(sec_cnt / total_typed * 100, 1)
    hiper_pct = round(100.0 - sec_pct, 1)

    # 최근 30일 내 Critical (9.0+) 또는 신규 HIPER 여부 확인
    since = (today - timedelta(days=30)).strftime("%Y%m%d")
    recent_apar = [r for r in apar_rows if r.get("issued", "") >= since]
    has_crit = any((s := cvss_max(r)) and s >= 9.0 for r in recent_apar)
    has_hiper = any(r.get("type") == "hiper" for r in recent_apar)
    tip_msg = "최근 30일 내 Critical 또는 신규 HIPER 감지"
    alert_badge = (f"<span class='badge-alert' data-tip='{tip_msg}' title='{tip_msg}'>!</span>"
                   if (has_crit or has_hiper) else "")

    bar_title = f"보안(sec) {sec_cnt:,}건 ({sec_pct}%) | HIPER {hiper_cnt:,}건 ({hiper_pct}%)"
    indicator_bar = (f"<div class='card-indicator-line' "
                     f"style='background:linear-gradient(90deg,#0f62fe 0%,#0f62fe {sec_pct}%,#da1e28 {sec_pct}%,#da1e28 100%);' "
                     f"data-tip='{bar_title}' title='{bar_title}'></div>")

    cards.append(
        f"<div class='card ok'>"
        f"<div class='card-head'><span class='l'>APAR(보안/HIPER)</span>{alert_badge}</div>"
        f"<div class='v'>{apar_cnt:,}</div>"
        f"<div class='s'>보안 {sec_cnt:,} / HIPER {hiper_cnt:,}</div>"
        f"<div class='s-bot'>마지막 조회: {escape(apar_last)}</div>"
        f"{indicator_bar}"
        f"</div>"
    )

    # 2. AIX 버전별 정보
    st_aix = state.get("aix", {})
    aix_rows = data.get("aix", [])
    aix_ended = sum(1 for r in aix_rows if (d := _parse(r.get("eosps"))) and d < today)
    aix_active = len(aix_rows) - aix_ended
    aix_last = st_aix.get("last_check", "-")
    cards.append(
        f"<div class='card ok'>"
        f"<div class='card-head'><span class='l'>AIX 버전 정보</span></div>"
        f"<div class='v'>{aix_active:,}</div>"
        f"<div class='s'>선택 {len(aix_rows):,} / 미스 {aix_ended:,}</div>"
        f"<div class='s-bot'>마지막 조회: {escape(aix_last)}</div>"
        f"</div>"
    )

    # 3. FW 버전별 정보
    st_fw = state.get("fw", {})
    fw_rows = data.get("fw", [])
    fw_ended = sum(1 for r in fw_rows if (d := _parse(r.get("eosps"))) and d < today)
    fw_active = len(fw_rows) - fw_ended
    fw_last = st_fw.get("last_check", "-")
    cards.append(
        f"<div class='card ok'>"
        f"<div class='card-head'><span class='l'>FW 버전 정보</span></div>"
        f"<div class='v'>{fw_active:,}</div>"
        f"<div class='s'>선택 {len(fw_rows):,} / 미스 {fw_ended:,}</div>"
        f"<div class='s-bot'>마지막 조회: {escape(fw_last)}</div>"
        f"</div>"
    )

    # 4. 최근 30일 발행 APAR
    if "apar" in data:
        since = (today - timedelta(days=30)).strftime("%Y%m%d")
        recent_apar = [r for r in data["apar"] if r.get("issued", "") >= since]
        uniq = {}
        for r in recent_apar:
            k = (r.get("aparNo", ""), r.get("apAbstract", ""))
            uniq[k] = max(uniq.get(k) or 0, cvss_max(r) or 0)
        crit = sum(1 for s in uniq.values() if s >= 9)
        high = sum(1 for s in uniq.values() if 7 <= s < 9)
        cards.append(
            f"<div class='card'>"
            f"<div class='card-head'><span class='l'>최근 30일 발행 APAR</span></div>"
            f"<div class='v'>{len(uniq):,}</div>"
            f"<div class='s'>Critical {crit} | High {high}</div>"
            f"<div><span class='pill-cnt'>리포트 {len(recent_apar)}건</span></div>"
            f"</div>"
        )

    # 5. 최근 7일 변경
    recent = [h for h in history if (today - datetime.fromisoformat(h["time"]).date()).days < 7]
    cards.append(
        f"<div class='card'>"
        f"<div class='card-head'><span class='l'>최근 7일 변경</span></div>"
        f"<div class='v'>{len(recent):,}</div>"
        f"<div class='s'>선제 디텍 {len(history):,}건</div>"
        f"</div>"
    )

    # 6. EoS 임박 (180일 이내)
    soon = sum(1 for rows in data.values() for r in rows
               if (d := _parse(r.get("eosps"))) and 0 <= (d - today).days <= EOS_SOON_DAYS)
    ended = sum(1 for rows in data.values() for r in rows
                if (d := _parse(r.get("eosps"))) and d < today)
    eos_cls = "eos-zero" if soon == 0 else "warn"
    cards.append(
        f"<div class='card {eos_cls}'>"
        f"<div class='card-head'><span class='l'>EoS 임박 ({EOS_SOON_DAYS}일 이내)</span></div>"
        f"<div class='v'>{soon:,}</div>"
        f"<div class='s'>이미 EoS {ended:,}건</div>"
        f"</div>"
    )

    # 변경 이력
    if history:
        rows = []
        tag_icons = {"added": "⊕", "removed": "⊘", "changed": "🕒"}
        label = {"added": "추가", "removed": "삭제", "changed": "변경"}
        for h in reversed(history[-100:]):
            t = h["type"]
            tag_html = f"<span class='tag t-{t}'><span class='tag-ic'>{tag_icons.get(t, '')}</span> {label.get(t, t)}</span>"
            rows.append(f"<tr><td>{escape(h['time'][:16].replace('T', ' '))}</td><td>{escape(h['product'])}</td>"
                        f"<td>{tag_html}</td>"
                        f"{_hist_key_cell(h)}{_hist_detail_cell(h['detail'])}</tr>")
        hist_html = (f"<div class='wrap'><table id='hist-table'><thead><tr><th{DESC}>시각 &darr;&uarr;</th><th>제품</th><th>구분</th><th>항목</th>"
                     f"<th>상세</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
    else:
        hist_html = "<div class='empty'>아직 감지된 변경이 없습니다. (최초 실행 이후 변경이 생기면 여기에 기록됩니다)</div>"

    errs = "".join(f"<div class='err' style='padding:8px 18px'>{escape(p)}: {escape(s['error'])}</div>"
                   for p, s in state.items() if s.get("error"))

    cols = {"aix": ["input", "ga", "eosps", "nextpack", "update", "upgrade"],
            "fw": ["input", "mtm", "ga", "eosps", "nextPack", "disruptive", "update", "upgrade"]}
    tabs = "".join(f"<button data-p='{p}' onclick=\"show('{p}')\" class='{'on' if i == 0 else ''}'>"
                   f"{escape(NAMES.get(p, p.upper()))} ({len(data[p])})</button>" for i, p in enumerate(products))
    hidden = " style='display:none'"

    def pane_body(p):
        if p == "apar":
            return _apar_table(data[p])
        return _table(p, data[p], cols.get(p, ["input", "ga", "eosps"]), today)

    panes = "".join(f"<div class='pane' id='pane-{p}'{'' if i == 0 else hidden}>{pane_body(p)}</div>"
                    for i, p in enumerate(products))

    apar_filters = ""
    if "apar" in products:
        vis = "contents" if products[0] == "apar" else "none"
        apar_filters = (
            f"<span id='apar-filters' style='display:{vis}'>"
            "<select id='f-sev' onchange='filt()'><option value=''>심각도: 전체</option>"
            "<option value='critical'>Critical (9.0+)</option><option value='critical,high'>High 이상 (7.0+)</option>"
            "<option value='critical,high,medium'>Medium 이상 (4.0+)</option></select>"
            "<select id='f-prod' onchange='filt()'><option value=''>제품: 전체</option>"
            "<option value='aix'>AIX</option><option value='vios'>VIOS</option></select>"
            "<select id='f-type' onchange='filt()'><option value=''>구분: 전체</option>"
            "<option value='sec'>보안(sec)</option><option value='hiper'>HIPER</option></select></span>")

    fw_filters = ""
    if "fw" in products:
        vis_fw = "contents" if products[0] == "fw" else "none"
        fw_filters = (
            f"<span id='fw-filters' style='display:{vis_fw}'>"
            "<select id='f-chip' onchange='filt()'><option value=''>프로세서/칩셋: 전체</option>"
            "<option value='power10'>POWER10 (E1080, E1050, S1024, S1022, S1014 등)</option>"
            "<option value='power9'>POWER9 (E980, E950, S924, S922, S914 등)</option>"
            "<option value='power8'>POWER8 (E880, E870, E850, S824, S822 등)</option>"
            "<option value='power7'>POWER7 / 7+ (795, 780, 770, 750, 740, 720 등)</option>"
            "<option value='power6'>POWER6 / 6+ (MMA, 570, 550, 520 등)</option>"
            "<option value='power5'>POWER5 이하 레거시</option></select></span>")

    level_section = level_script = ""
    if "apar" in data:
        level_json = json.dumps(_level_data(data["apar"]), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        level_script = f"<script>{LEVEL_JS.replace('__DATA__', level_json)}</script>"
        level_section = (
            "<section><div class='sec-head'>"
            "<div style='display:flex;align-items:center;gap:10px;'><h2>AIX 버전별 설치 필요 efix (AIX TL-SP)</h2><span class='pill-badge'>Level Matrix</span></div>"
            "<span style='font-size:12px;color:#64748b'>버전 및 TL / SP를 선택하면 해당 레벨에 설치 필요한 efix 및 APAR를 조회합니다.</span>"
            "</div>"
            "<div id='lv-matrix' class='step-matrix'></div>"
            "<div class='lv-result-bar'>"
            "<div id='lv-path-badge' class='lv-breadcrumb'></div>"
            "<span id='lv-ctl' style='display:none'>"
            "<div class='search-box'><svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><circle cx='11' cy='11' r='8'/><line x1='21' y1='21' x2='16.65' y2='16.65'/></svg><input id='lv-q' placeholder='결과 내 검색 (APAR, CVE, 요약)'></div>"
            "<select id='lv-sev'><option value=''>심각도: 전체</option>"
            "<option value='critical'>Critical (9.0+)</option><option value='critical,high'>High 이상 (7.0+)</option>"
            "<option value='critical,high,medium'>Medium 이상 (4.0+)</option></select>"
            "<select id='lv-typ'><option value=''>구분: 전체</option>"
            "<option value='sec'>보안(sec)</option><option value='hiper'>HIPER</option></select>"
            "<select id='lv-reb'><option value=''>재부팅: 전체</option>"
            "<option value='yes'>필요(yes)</option><option value='no'>불필요(no)</option><option value='LU'>LU</option></select>"
            "</span>"
            "<span class='cnt' id='lv-sum'></span>"
            "</div>"
            "<div id='lv-out'></div></section>")

    dashboard_file = cfg.get("dashboard_file", "dashboard.html")
    html = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<title>IBM FLRT Monitor</title>
<link rel="icon" type="image/svg+xml" href="{FAVICON}">
<style>{CSS}</style></head><body>
<header class="top-nav">
  {IBM_LOGO_SVG}
  <span class="nav-sep">|</span>
  <span class="nav-brand">IBM FLRT Monitor</span>
  <span class="nav-sub">AIX APAR 보안 패치 및 OS·FW 신규 버전 모니터링</span>
</header>
<main>
<div class="page-header">
  <div class="title-row">
    <h1 class="page-title">IBM FLRT Monitor (AIX APAR 보안 패치 / OS·FW 신규 버전)</h1>
    <span class="pill-badge">APAR &amp; Release Tracker</span>
  </div>
  <div class="meta-row">
    <div class="meta-left">
      <span>갱신: {datetime.now():%Y-%m-%d %H:%M}</span>
      <span class="meta-sep">|</span>
      <span>데이터 출처: <a href="https://esupport.ibm.com/customercare/flrt/mtm" target="_blank" rel="noopener" style="color:#64748b;text-decoration:underline">esupport.ibm.com/customercare/flrt/mtm</a></span>
    </div>
    <div class="meta-right">
      <button class="btn-icon-text" onclick="location.reload()" title="새로고침">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
        새로고침
      </button>
      <button class="btn-icon" onclick="exportCSV()" title="CSV 내보내기">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
      </button>
      <button class="btn-icon" title="보기 설정">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>
      </button>
      <button class="btn-icon" title="필터">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>
      </button>
    </div>
  </div>
</div>

<div class="cards">{''.join(cards)}</div>

<section>
  <div class="sec-head">
    <h2>변경 이력 (최근 100건)</h2>
    <div class="search-box">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="text" id="hist-q" placeholder="검색" oninput="filtHist()">
    </div>
  </div>
  {errs}{hist_html}
</section>

<section>
  <div class="sec-head">
    <h2>현재 데이터</h2>
  </div>
  <div class="tabs">{tabs}</div>
  <div class="bar">
    <div class="search-box">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input id="q" placeholder="검색 (버전, MTM, APAR, CVE 등)" oninput="filt()">
    </div>
    {apar_filters}
    {fw_filters}
    <span class="cnt" id="cnt"></span>
  </div>
  {panes}
</section>

{level_section}
</main><script>{JS}</script>{level_script}</body></html>"""
    (base_dir / dashboard_file).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    from pathlib import Path
    base = Path(__file__).resolve().parent
    _cfg = json.loads((base / "config.example.json").read_text(encoding="utf-8-sig")) if (base / "config.example.json").exists() else {
        "products": ["apar", "aix", "fw"], "snapshot_dir": "snapshots", "dashboard_file": "dashboard.html"
    }
    _state = json.loads((base / "state.json").read_text(encoding="utf-8-sig")) if (base / "state.json").exists() else {}
    _hist = json.loads((base / "history.json").read_text(encoding="utf-8-sig")) if (base / "history.json").exists() else []
    render(base, _cfg, _state, _hist)
    print("dashboard.html generated successfully.")

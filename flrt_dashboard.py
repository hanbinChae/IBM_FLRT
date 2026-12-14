"""스냅샷, 변경 이력, 실행 상태로 정적 dashboard.html 을 생성합니다."""
import json
import re
from datetime import date, datetime, timedelta
from html import escape

EOS_SOON_DAYS = 180
NAMES = {"apar": "APAR(보안/HIPER)", "aix": "AIX 버전별 정보", "fw": "FW 버전별 정보"}

CSS = """
*{box-sizing:border-box}
body{font:14px/1.5 -apple-system,"Segoe UI",system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1f2328}
header{background:#161616;color:#fff;padding:16px 28px}
header h1{margin:0;font-size:18px;font-weight:600}
header .sub{color:#c6c6c6;font-size:12px;margin-top:2px}
main{max-width:1280px;margin:0 auto;padding:20px 28px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:20px}
.card{background:#fff;border:1px solid #e0e0e0;border-radius:4px;padding:14px 16px}
.card .l{color:#57606a;font-size:12px}
.card .v{font-size:26px;font-weight:600}
.card .s{font-size:12px;color:#57606a}
.card.warn .v{color:#b45309}.card.bad .v{color:#da1e28}.card.ok .v{color:#198038}
section{background:#fff;border:1px solid #e0e0e0;border-radius:4px;margin-bottom:20px}
section>h2{margin:0;padding:12px 16px;font-size:15px;border-bottom:1px solid #e0e0e0}
.wrap{overflow:auto;max-height:560px;resize:vertical;min-height:80px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:6px 12px;border-bottom:1px solid #eee;white-space:nowrap}
td{overflow:hidden;text-overflow:ellipsis}
th{position:sticky;top:0;background:#f4f5f7;font-weight:600;z-index:1;cursor:pointer;user-select:none;overflow:hidden;text-overflow:ellipsis}
td.mtm,td.wc{white-space:normal;word-break:break-word;min-width:0;line-height:1.45}
#pane-apar td{vertical-align:top}
.mscroll{display:block;max-height:130px;overflow-y:auto;padding-right:4px}
.mmore,.mless{font-size:11px;white-space:nowrap}
.rz{position:absolute;top:0;right:0;width:7px;height:100%;cursor:col-resize}
.rz:hover{background:rgba(15,98,254,.35)}
th:hover{background:#e8eaed}
th[data-d=asc]::after{content:" \\25B2";color:#0f62fe;font-size:10px}
th[data-d=desc]::after{content:" \\25BC";color:#0f62fe;font-size:10px}
tr:hover td{background:#fafbfc}
.tag{display:inline-block;padding:0 8px;border-radius:10px;font-size:11px;font-weight:600}
.t-added,.t-ok{background:#defbe6;color:#198038}
.t-removed,.t-eos,.t-critical{background:#fff1f1;color:#da1e28}
.t-changed,.t-soon,.t-medium{background:#fcf4d6;color:#8a6100}
.t-high{background:#ffe8d6;color:#c2410c}
.t-low{background:#e5f0ff;color:#0043ce}
.empty{padding:16px;color:#57606a}
.bar{padding:10px 16px;border-bottom:1px solid #e0e0e0;display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.bar input{width:320px;padding:6px 10px;border:1px solid #c6c6c6;border-radius:3px;font:inherit}
.bar select{padding:6px 8px;border:1px solid #c6c6c6;border-radius:3px;font:inherit;background:#fff}
.bar .cnt{color:#57606a;font-size:12px;margin-left:auto}
.tabs{display:flex;gap:4px;padding:8px 16px 0;border-bottom:1px solid #e0e0e0}
.tabs button{border:0;background:none;padding:8px 14px;font:inherit;cursor:pointer;border-bottom:2px solid transparent}
.tabs button.on{border-color:#0f62fe;color:#0f62fe;font-weight:600}
.err{color:#da1e28}
a{color:#0f62fe;text-decoration:none}
"""

JS = """
function show(p){
  document.querySelectorAll('.pane').forEach(e=>e.style.display=e.id==='pane-'+p?'':'none');
  document.querySelectorAll('.tabs button').forEach(b=>b.classList.toggle('on',b.dataset.p===p));
  const af=document.getElementById('apar-filters');
  if(af)af.style.display=p==='apar'?'contents':'none';
  initAll();
  filt();
}
// 표 크기 조절: 헤더 경계 드래그=컬럼 너비, 표 오른쪽 아래 모서리 드래그=높이.
// 숨겨진 탭은 너비를 잴 수 없으므로 처음 보일 때 초기화합니다.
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
  const sev=g('f-sev'),prod=g('f-prod'),typ=g('f-type');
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
      r.style.display=ok?'':'none';
      total++;if(ok)shown++;
    });
  });
  const c=document.getElementById('cnt');
  if(c)c.textContent=shown+' / '+total+'건';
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

# AIX 버전(TL-SP)별 efix 조회. 데이터는 __DATA__ 자리에 JSON 으로 삽입됩니다(브라우저에서 필터링/정렬).
# 버전 입력창은 datalist 자동완성을 쓰고, 결과 표는 검색/필터/열 정렬을 지원합니다.
LEVEL_JS = """
(function(){
const D=__DATA__;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ok=u=>typeof u==='string'&&/^(https?|ftp):\\/\\//.test(u);
const $=id=>document.getElementById(id);
const inp=$('lv-in');
if(!inp)return;
const SP=/^\\d{4}-\\d{2}-\\d{2}$/;
const lv=Array.from(new Set(D.flatMap(r=>r.v.filter(v=>SP.test(v))))).sort((a,b)=>b.localeCompare(a,undefined,{numeric:true}));
const lvSet=new Set(lv);
$('lv-list').innerHTML=lv.map(l=>'<option value="'+l+'">').join('');
// 매칭 규칙
// 1) versions 에 해당 SP(7300-02-04) 또는 빌드 표기(7300-02-04-2520)가 있으면 해당합니다.
// 2) TL 표기(7300-02)는 그 TL 의 SP 가 하나도 명시되지 않은 경우에만 TL 전체로 봅니다.
//    SP 가 따로 나열돼 있으면 나열된 SP 만 영향 대상이므로 TL 표기는 무시합니다.
// 3) 2)로 걸린 경우에 한해, fixedIn 이 같은 TL 의 SP 이고 조회 버전이 그 이상이면 이미 수정된 것으로 제외합니다.
//    versions 에 SP 가 명시된 경우는 fixedIn 과 모순되더라도 숨기지 않습니다(필요한 수정이 가려지는 쪽이 더 위험).
const SPX=/^\\d{4}-\\d{2}-\\d{2}$/;
const hit=(r,l)=>{
  if(r.v.some(v=>v===l||v.startsWith(l+'-')))return true;
  const tl=l.slice(0,7);
  if(!r.v.includes(tl)||r.v.some(v=>v.length>7&&v.startsWith(tl+'-')))return false;
  return !(SPX.test(r.x)&&r.x.slice(0,7)===tl&&l>=r.x);
};
// [열 제목, 정렬 값]. 빈 값은 정렬 방향과 관계없이 항상 맨 아래로 보냅니다.
const COLS=[['발행일',r=>r.i],['구분',r=>r.t],['APAR / CVE',r=>r.n],['심각도',r=>r.c],['요약',r=>r.a],
  ['efix 파일',r=>r.f.join(' ')],['재부팅',r=>r.r],['fixedIn',r=>r.x],['다운로드',r=>ok(r.d)?'1':'']];
const out=$('lv-out'),ctl=$('lv-ctl'),sum=$('lv-sum');
out.innerHTML='<div style="overflow:auto;max-height:520px"><table><thead><tr>'
  +COLS.map((c,i)=>'<th id="lv-h'+i+'" data-i="'+i+'">'+c[0]+'</th>').join('')
  +'</tr></thead><tbody id="lv-tb"></tbody></table></div>'
  +'<div style="padding:10px 16px"><div style="color:#57606a;font-size:12px;margin-bottom:4px">efix 파일 목록 (현재 필터 기준, 중복 제거, 클릭하면 전체 선택)</div>'
  +'<textarea id="lv-ta" readonly style="width:100%;height:120px;font:12px/1.4 Consolas,monospace" onfocus="this.select()"></textarea></div>';
out.style.display='none';
let cur=null,sk=0,sd='desc';
const empty=v=>v===''||v==null||v==='null';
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
  sum.textContent=cur.l+' : APAR '+rs.length+' / '+cur.rows.length+'건 · efix 파일 '+fx.length+'개 · 재부팅 필요 '+rs.filter(r=>r.r==='yes').length+'건';
  $('lv-tb').innerHTML=rs.length?rs.map(r=>{
    const d=r.i.length===8?r.i.slice(0,4)+'-'+r.i.slice(4,6)+'-'+r.i.slice(6):r.i;
    const apar=ok(r.b)?'<a href="'+esc(r.b)+'" target="_blank" rel="noopener">'+esc(r.n)+'</a>':esc(r.n);
    const dl=ok(r.d)?'<a href="'+esc(r.d)+'" target="_blank" rel="noopener">다운로드</a>':esc(r.d&&r.d!=='null'?r.d:'');
    const sv=r.s?'<span class="tag t-'+r.s+'">'+r.c.toFixed(1)+' '+r.s+'</span>':'';
    return '<tr><td>'+esc(d)+'</td><td>'+esc(r.t)+'</td><td>'+apar+'</td><td>'+sv+'</td><td style="white-space:normal;min-width:260px">'+esc(r.a)
      +'</td><td style="white-space:normal;word-break:break-all;min-width:240px">'+r.f.map(esc).join('<br>')+'</td><td>'+esc(r.r)+'</td><td>'+esc(r.x)+'</td><td>'+dl+'</td></tr>';
  }).join(''):'<tr><td colspan="'+COLS.length+'" style="color:#57606a">조건에 맞는 APAR가 없습니다</td></tr>';
  $('lv-ta').value=fx.join('\\n');
  COLS.forEach((c,i)=>{const h=$('lv-h'+i);if(i===sk)h.setAttribute('data-d',sd);else h.removeAttribute('data-d')});
}
function pick(){
  const v=inp.value.trim();
  if(lvSet.has(v)){
    cur={l:v,rows:D.filter(r=>hit(r,v)).sort((a,b)=>b.i.localeCompare(a.i))};
    ctl.style.display='contents';out.style.display='';view();return;
  }
  cur=null;ctl.style.display='none';out.style.display='none';
  if(!v){sum.textContent='';return}
  const n=lv.filter(l=>l.includes(v)).length;
  sum.textContent=n?'"'+v+'" 포함 버전 '+n+'개 - 목록에서 선택하세요':'일치하는 버전이 없습니다';
}
inp.addEventListener('input',pick);
inp.addEventListener('change',pick);
['lv-q','lv-sev','lv-reb','lv-typ'].forEach(id=>{const e=$(id);e.addEventListener('input',view);e.addEventListener('change',view)});
out.addEventListener('click',e=>{
  const th=e.target.closest('th[data-i]');
  if(!th)return;
  const i=+th.dataset.i;
  if(i===sk)sd=sd==='asc'?'desc':'asc';else{sk=i;sd='asc'}
  view();
});
})();
"""

# 파일셋별 fix 조회. OpenSSL/OpenSSH/BIND 같은 번들 소프트웨어를 포함해 파일셋이 있는 모든 AIX APAR 를 대상으로 합니다.
# 입력한 파일셋 이름(부분 일치, 쉼표/공백으로 여러 개는 OR)이 영향 파일셋에 포함된 APAR 와 해당 파일셋의 영향 버전 범위를 보여줍니다.
FILESET_JS = """
(function(){
const D=__DATA__;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ok=u=>typeof u==='string'&&/^(https?|ftp):\\/\\//.test(u);
const $=id=>document.getElementById(id);
const inp=$('fs-in');
if(!inp)return;
const nm=p=>p.split(':')[0];
const names=Array.from(new Set(D.flatMap(r=>r.p.map(nm)))).sort();
$('fs-list').innerHTML=names.map(n=>'<option value="'+esc(n)+'">').join('');
// 'See Bulletin' 처럼 파일명이 아닌 안내 문구는 한 줄로 합쳐 보여줍니다.
const fxOf=r=>r.f.length&&r.f.every(x=>x.indexOf('.')>=0)?r.f:(r.f.length?[r.f.join(' ')]:[]);
const COLS=[['발행일',r=>r.i],['구분',r=>r.t],['APAR / CVE',r=>r.n],['심각도',r=>r.c],['요약',r=>r.a],
  ['영향 파일셋 (버전 범위)',r=>r.m.join(' ')],['fixedIn / efix',r=>r.x+' '+r.f.join(' ')],['재부팅',r=>r.r],
  ['권고문',r=>ok(r.b)?'1':''],['다운로드',r=>ok(r.d)?'1':'']];
const out=$('fs-out'),sum=$('fs-sum');
out.innerHTML='<div style="overflow:auto;max-height:520px"><table><thead><tr>'
  +COLS.map((c,i)=>'<th id="fs-h'+i+'" data-i="'+i+'">'+c[0]+'</th>').join('')
  +'</tr></thead><tbody id="fs-tb"></tbody></table></div>';
out.style.display='none';
let sk=0,sd='desc';
const empty=v=>v===''||v==null||v==='null';
function view(){
  const qs=inp.value.toLowerCase().split(/[\\s,]+/).filter(Boolean);
  if(!qs.length){out.style.display='none';sum.textContent='';return}
  const toks=$('fs-q').value.toLowerCase().split(/\\s+/).filter(Boolean);
  const sev=$('fs-sev').value,typ=$('fs-typ').value;
  let rs=[];
  D.forEach(r=>{
    const m=r.p.filter(p=>{const n=nm(p).toLowerCase();return qs.some(q=>n.includes(q))});
    if(!m.length)return;
    if(toks.length){const s=(r.n+' '+r.k+' '+r.a+' '+r.x+' '+r.f.join(' ')).toLowerCase();if(!toks.every(t=>s.includes(t)))return}
    if(sev&&!sev.split(',').includes(r.s))return;
    if(typ&&r.t!==typ)return;
    rs.push(Object.assign({},r,{m:m}));
  });
  const f=COLS[sk][1],mul=sd==='asc'?1:-1;
  rs.sort((a,b)=>{
    const x=f(a),y=f(b),ex=empty(x),ey=empty(y);
    if(ex||ey)return ex&&ey?0:ex?1:-1;
    const c=typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y),undefined,{numeric:true});
    return mul*c;
  });
  const fsn=new Set(rs.flatMap(r=>r.m.map(nm)));
  sum.textContent='APAR '+rs.length+'건 · 파일셋 '+fsn.size+'개';
  out.style.display='';
  $('fs-tb').innerHTML=rs.length?rs.map(r=>{
    const d=r.i.length===8?r.i.slice(0,4)+'-'+r.i.slice(4,6)+'-'+r.i.slice(6):r.i;
    const bu=ok(r.b)?'<a href="'+esc(r.b)+'" target="_blank" rel="noopener">보기</a>':'';
    const dl=ok(r.d)?'<a href="'+esc(r.d)+'" target="_blank" rel="noopener">다운로드</a>':esc(r.d&&r.d!=='null'?r.d:'');
    const sv=r.s?'<span class="tag t-'+r.s+'">'+r.c.toFixed(1)+' '+r.s+'</span>':'';
    const fx=(r.x?'<b>'+esc(r.x)+'</b><br>':'')+fxOf(r).map(esc).join('<br>');
    return '<tr><td>'+esc(d)+'</td><td>'+esc(r.t)+'</td><td>'+esc(r.n)+'</td><td>'+sv+'</td><td style="white-space:normal;min-width:260px">'+esc(r.a)
      +'</td><td style="white-space:normal;word-break:break-all;min-width:220px">'+r.m.map(esc).join('<br>')
      +'</td><td style="white-space:normal;word-break:break-all;min-width:200px">'+fx+'</td><td>'+esc(r.r)+'</td><td>'+bu+'</td><td>'+dl+'</td></tr>';
  }).join(''):'<tr><td colspan="'+COLS.length+'" style="color:#57606a">조건에 맞는 APAR가 없습니다</td></tr>';
  COLS.forEach((c,i)=>{const h=$('fs-h'+i);if(i===sk)h.setAttribute('data-d',sd);else h.removeAttribute('data-d')});
}
['fs-in','fs-q','fs-sev','fs-typ'].forEach(id=>{const e=$(id);e.addEventListener('input',view);e.addEventListener('change',view)});
out.addEventListener('click',e=>{
  const th=e.target.closest('th[data-i]');
  if(!th)return;
  const i=+th.dataset.i;
  if(i===sk)sd=sd==='asc'?'desc':'asc';else{sk=i;sd='asc'}
  view();
});
})();
"""


# "CVE-2025-1:6.8" 형태가 기본이지만 "CVE-2015-8241:" + "5.9" 로 쪼개진 값도 있어 점수만 뽑습니다.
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
# 값 컬럼 -> URL 컬럼. 값이 있으면 항상 URL도 있음(데이터 확인 완료).
URL_OF = {"input": "inputurl", "update": "updateurl", "upgrade": "upgradeurl"}


def _ok(url):
    return isinstance(url, str) and url.startswith(("http://", "https://", "ftp://"))


def _a(url, text):
    """유효한 URL이면 링크, 아니면 텍스트만 반환합니다."""
    if text and _ok(url):
        return f"<a href=\"{escape(url)}\" target=\"_blank\" rel=\"noopener\">{escape(text)}</a>"
    return escape(text or "")


MTM_SHOW = 3


def _list_cell(items, suffix="개"):
    """목록 값. 앞 MTM_SHOW개만 보이고 '외 N'을 클릭하면 전체가 펼쳐집니다(접기로 복귀)."""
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
    """쉼표로 구분된 장비 모델 문자열(FW mtm)."""
    return _list_cell((value or "").split(","))


def _table(rows, cols, today):
    head = "".join(f"<th{DESC if c == 'ga' else ''}>{escape(c)}</th>" for c in cols) + "<th>Service 상태</th>"
    body = []
    for r in rows:
        tds = "".join(
            _mtm_cell(r.get(c)) if c == "mtm" else
            f"<td>{_a(r.get(URL_OF[c]), str(r.get(c, ''))) if c in URL_OF else escape(str(r.get(c, '')))}</td>"
            for c in cols)
        body.append(f"<tr>{tds}<td data-v=\"{escape(r.get('eosps', ''))}\">{_eos_tag(r.get('eosps'), today)}</td></tr>")
    return f"<div class='wrap'><table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"


# 컬럼 폭(px). 긴 텍스트(요약/fixedIn/대상 버전)는 줄바꿈해서 폭을 고정하고, 짧은 값은 한 줄로 둡니다.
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
            download = escape(str(du))  # 'See advisory', 'Out of Support' 등 안내 문구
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
    """AIX 레벨(TL-SP)이 지정된 APAR 만 추려 브라우저 조회용 최소 필드로 변환합니다."""
    lvl = re.compile(r"^\d{4}-\d{2}(-\d{2})?(-\d{4})?$")
    out = []
    for r in rows:
        if r.get("product") != "aix":
            continue
        vers = [v for v in r.get("versions") or [] if lvl.match(v)]
        if not vers:
            continue  # OpenSSH 같은 번들 소프트웨어 건은 OS 레벨로 판단할 수 없어 제외
        score = cvss_max(r)
        out.append({"v": vers, "i": r.get("issued", ""), "t": r.get("type", ""), "n": r.get("aparNo", ""),
                    "a": r.get("apAbstract", ""), "k": " ".join(r.get("aparNoSet") or []),
                    "f": r.get("ifixes") or [], "r": r.get("reboot", ""),
                    "x": r.get("fixedIn", ""), "b": r.get("bulletinUrl"), "d": r.get("downloadUrl"),
                    "c": score, "s": severity(score)})
    return out


def _fileset_data(rows):
    """파일셋 정보가 있는 AIX APAR 를 파일셋별 fix 조회용 최소 필드로 변환합니다."""
    out = []
    for r in rows:
        if r.get("product") != "aix" or not r.get("filesets"):
            continue
        score = cvss_max(r)
        out.append({"p": r["filesets"], "i": r.get("issued", ""), "t": r.get("type", ""), "n": r.get("aparNo", ""),
                    "a": r.get("apAbstract", ""), "k": " ".join(r.get("aparNoSet") or []),
                    "f": r.get("ifixes") or [], "r": r.get("reboot", ""), "x": r.get("fixedIn", ""),
                    "b": r.get("bulletinUrl"), "d": r.get("downloadUrl"), "c": score, "s": severity(score)})
    return out


def _load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _sorted_rows(product, rows):
    if product == "apar":
        return sorted(rows, key=lambda r: r.get("issued", ""), reverse=True)
    return sorted(rows, key=lambda r: (r.get("ga", ""), r.get("input", "")), reverse=True)


def render(base_dir, cfg, state, history):
    today = date.today()
    products = cfg["products"]
    snap_dir = base_dir / cfg["snapshot_dir"]
    data = {p: _sorted_rows(p, _load(snap_dir / f"{p}.json", {}).values()) for p in products}

    # 요약 카드
    cards = []
    for p in products:
        st = state.get(p, {})
        failed = bool(st.get("error"))
        cls = "bad" if failed else "ok"
        sub = f"마지막 조회 {escape(st.get('last_check', '-'))}" + (" (실패)" if failed else "")
        big = len(data[p])
        if p != "apar":
            # 지원 일정 데이터는 EoS 가 이미 지난 항목이 대부분이라, 큰 숫자는 Service 중(EoS 미정 포함)으로 보여줍니다.
            ended = sum(1 for r in data[p] if (d := _parse(r.get("eosps"))) and d < today)
            big = len(data[p]) - ended
            sub = f"전체 {len(data[p])} · EoS {ended}<br>{sub}"
        cards.append(f"<div class='card {cls}'><div class='l'>{escape(NAMES.get(p, p.upper()))}</div>"
                     f"<div class='v'>{big}</div><div class='s'>{sub}</div></div>")
    if "apar" in data:
        since = (today - timedelta(days=30)).strftime("%Y%m%d")
        recent_apar = [r for r in data["apar"] if r.get("issued", "") >= since]
        # 같은 APAR 가 AIX/VIOS, TL/SP 계열별로 여러 레코드로 올라오므로 (번호, 요약) 기준 고유 건수로 셉니다.
        # 점수는 묶음 안의 가장 높은 CVSS 로 판정합니다.
        uniq = {}
        for r in recent_apar:
            k = (r.get("aparNo", ""), r.get("apAbstract", ""))
            uniq[k] = max(uniq.get(k) or 0, cvss_max(r) or 0)
        crit = sum(1 for s in uniq.values() if s >= 9)
        high = sum(1 for s in uniq.values() if 7 <= s < 9)
        cards.append(f"<div class='card {'warn' if crit else ''}'><div class='l'>최근 30일 발행 APAR</div>"
                     f"<div class='v'>{len(uniq)}</div>"
                     f"<div class='s'>Critical {crit} / High {high} · 레코드 {len(recent_apar)}건</div></div>")
    soon = sum(1 for rows in data.values() for r in rows
               if (d := _parse(r.get("eosps"))) and 0 <= (d - today).days <= EOS_SOON_DAYS)
    ended = sum(1 for rows in data.values() for r in rows
                if (d := _parse(r.get("eosps"))) and d < today)
    recent = [h for h in history if (today - datetime.fromisoformat(h["time"]).date()).days < 7]
    cards.append(f"<div class='card {'warn' if recent else ''}'><div class='l'>최근 7일 변경</div>"
                 f"<div class='v'>{len(recent)}</div><div class='s'>전체 이력 {len(history)}건</div></div>")
    cards.append(f"<div class='card {'warn' if soon else ''}'><div class='l'>EoS 임박 ({EOS_SOON_DAYS}일 이내)</div>"
                 f"<div class='v'>{soon}</div><div class='s'>이미 EoS {ended}건</div></div>")

    # 변경 이력
    if history:
        rows = []
        label = {"added": "추가", "removed": "삭제", "changed": "변경"}
        for h in reversed(history[-100:]):
            rows.append(f"<tr><td>{escape(h['time'][:16].replace('T', ' '))}</td><td>{escape(h['product'])}</td>"
                        f"<td><span class='tag t-{h['type']}'>{label[h['type']]}</span></td>"
                        f"<td>{escape(h['key'])}</td><td>{escape(h['detail'])}</td></tr>")
        hist_html = (f"<div class='wrap'><table><thead><tr><th{DESC}>시각</th><th>제품</th><th>구분</th><th>항목</th>"
                     f"<th>상세</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
    else:
        hist_html = "<div class='empty'>아직 감지된 변경이 없습니다. (최초 실행 이후 변경이 생기면 여기에 기록됩니다)</div>"

    # 오류 표시
    errs = "".join(f"<div class='err' style='padding:8px 16px'>{escape(p)}: {escape(s['error'])}</div>"
                   for p, s in state.items() if s.get("error"))

    cols = {"aix": ["input", "ga", "eosps", "nextpack", "update", "upgrade"],
            "fw": ["input", "mtm", "ga", "eosps", "nextPack", "disruptive", "update", "upgrade"]}
    tabs = "".join(f"<button data-p='{p}' onclick=\"show('{p}')\" class='{'on' if i == 0 else ''}'>"
                   f"{escape(NAMES.get(p, p.upper()))} ({len(data[p])})</button>" for i, p in enumerate(products))
    hidden = " style='display:none'"

    def pane_body(p):
        if p == "apar":
            return _apar_table(data[p])
        return _table(data[p], cols.get(p, ["input", "ga", "eosps"]), today)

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

    level_section = level_script = ""
    if "apar" in data:
        fs_json = json.dumps(_fileset_data(data["apar"]), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        level_script += f"<script>{FILESET_JS.replace('__DATA__', fs_json)}</script>"
        level_json = json.dumps(_level_data(data["apar"]), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        level_script += f"<script>{LEVEL_JS.replace('__DATA__', level_json)}</script>"
        level_section = (
            "<section><h2>AIX 버전별 설치 필요 efix (AIX TL-SP)</h2>"
            "<div class='bar'>"
            "<input id='lv-in' list='lv-list' autocomplete='off' placeholder='AIX 버전 입력 또는 선택 (예: 7300-02-01)'>"
            "<datalist id='lv-list'></datalist>"
            "<span id='lv-ctl' style='display:none'>"
            "<input id='lv-q' placeholder='검색 (APAR, CVE, 요약, efix 파일명 - 공백으로 여러 단어)'>"
            "<select id='lv-sev'><option value=''>심각도: 전체</option>"
            "<option value='critical'>Critical (9.0+)</option><option value='critical,high'>High 이상 (7.0+)</option>"
            "<option value='critical,high,medium'>Medium 이상 (4.0+)</option></select>"
            "<select id='lv-typ'><option value=''>구분: 전체</option>"
            "<option value='sec'>보안(sec)</option><option value='hiper'>HIPER</option></select>"
            "<select id='lv-reb'><option value=''>재부팅: 전체</option>"
            "<option value='yes'>필요(yes)</option><option value='no'>불필요(no)</option><option value='LU'>LU</option></select>"
            "</span><span class='cnt' id='lv-sum'></span></div>"
            "<div class='empty' style='font-size:12px'>선택한 버전이 영향 대상(versions)에 포함된 APAR의 efix를 모아 보여줍니다. "
            "열 제목을 클릭하면 정렬됩니다. fixedIn 이상으로 업그레이드하면 해당 efix는 필요 없습니다. "
            "TL 단위(예: 7200-05)로만 표기된 APAR는 fixedIn이 조회 버전 이하일 때 제외됩니다. "
            "OpenSSH·BIND 같은 번들 소프트웨어 건은 OS 레벨로 판단할 수 없어 제외됩니다(아래 '파일셋별 fix 조회'에서 파일셋 이름으로 조회).</div>"
            "<div id='lv-out'></div></section>"
            "<section><h2>파일셋별 fix 조회 (OpenSSL · OpenSSH · BIND 등)</h2>"
            "<div class='bar'>"
            "<input id='fs-in' list='fs-list' autocomplete='off' placeholder='파일셋 이름 (예: openssl, openssh, bind - 쉼표로 여러 개)'>"
            "<datalist id='fs-list'></datalist>"
            "<input id='fs-q' placeholder='추가 검색 (APAR, CVE, 요약)'>"
            "<select id='fs-sev'><option value=''>심각도: 전체</option>"
            "<option value='critical'>Critical (9.0+)</option><option value='critical,high'>High 이상 (7.0+)</option>"
            "<option value='critical,high,medium'>Medium 이상 (4.0+)</option></select>"
            "<select id='fs-typ'><option value=''>구분: 전체</option>"
            "<option value='sec'>보안(sec)</option><option value='hiper'>HIPER</option></select>"
            "<span class='cnt' id='fs-sum'></span></div>"
            "<div class='empty' style='font-size:12px'>입력한 이름이 영향 파일셋에 포함된 APAR를 발행일 순으로 보여줍니다(부분 일치). "
            "영향 파일셋 열에는 입력과 일치하는 파일셋의 영향 버전 범위만 표시합니다. "
            "설치된 파일셋 버전이 범위에 속하면 해당 fix가 필요합니다. fixedIn이 'See Bulletin'인 건은 권고문과 다운로드 링크를 확인하세요. "
            "열 제목을 클릭하면 정렬됩니다.</div>"
            "<div id='fs-out'></div></section>")

    html = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<title>IBM FLRT Monitor</title><style>{CSS}</style></head><body>
<header><h1>IBM FLRT Monitor (AIX APAR / AIX·FW 버전 정보)</h1>
<div class="sub">갱신: {datetime.now():%Y-%m-%d %H:%M} · 데이터 출처: esupport.ibm.com/customercare/flrt</div></header>
<main>
<div class="cards">{''.join(cards)}</div>
<section><h2>변경 이력 (최근 100건)</h2>{errs}{hist_html}</section>
<section><h2>현재 데이터</h2>
<div class="tabs">{tabs}</div>
<div class="bar"><input id="q" placeholder="검색 (버전, MTM, APAR, CVE 등)" oninput="filt()">{apar_filters}
<span class="cnt" id="cnt"></span></div>
{panes}</section>
{level_section}
</main><script>{JS}</script>{level_script}</body></html>"""
    (base_dir / cfg["dashboard_file"]).write_text(html, encoding="utf-8")

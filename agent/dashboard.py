"""The camera grid: CSS/HTML/JS as self-contained strings (no external assets, works
offline on the client box). Polls /api/status and animates real data flow.

Exported in pieces so the wizard can inline the same grid into its final step instead of
nesting it in an iframe, while ``/dashboard`` keeps serving the standalone page:

    DASH_CSS        grid + card + density-tier styles
    DASH_KPI_HTML   the live/stalled/down pill cluster (goes in whichever header)
    DASH_GRID_HTML  the grid container + footer + detail panel
    DASH_JS         polling, keyed rendering, and the auto-density fitter
    DASHBOARD_HTML  the standalone page assembled from all of the above

The grid never scrolls. ``fit()`` measures the space it actually has and picks both the
column count and a card tier (full -> compact -> mini) so every camera is on screen.
"""

from theme import TOKENS_CSS, BASE_CSS, SPINNER_CSS, BRAND_CSS
from brand import LOGO_MARK, FAVICON

# ---------------------------------------------------------------------------
DASH_CSS = r"""
  /* ---- shell ---- */
  .gridwrap{flex:1;min-height:0;display:flex;padding:14px 16px 6px}
  .grid{flex:1;min-height:0;display:grid;gap:var(--gap);
        align-content:start;justify-content:center;overflow:hidden}
  .grid[data-scroll="1"]{overflow-y:auto}

  /* ---- card ---- */
  .cam{position:relative;background:var(--surface-2);border:1px solid var(--line-soft);
       border-radius:var(--r-lg);box-shadow:var(--shadow-2);overflow:hidden;
       display:flex;flex-direction:column;gap:9px;padding:12px 13px;min-height:0;min-width:0;
       transition:border-color var(--dur),box-shadow var(--dur),transform var(--dur)}
  .cam:hover{border-color:var(--line-strong);box-shadow:var(--shadow-3)}
  .cam:focus-within{border-color:var(--accent)}
  /* state is carried by an accent edge as well as the pill, so it survives the mini tier */
  .cam::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--muted)}
  .cam[data-state="live"]::before{background:var(--live)}
  .cam[data-state="stalled"]::before{background:var(--stall)}
  .cam[data-state="connecting"]::before,.cam[data-state="reconnecting"]::before{background:var(--accent)}
  .cam[data-state="error"]::before,.cam[data-state="down"]::before,
  .cam[data-state="stopped"]::before{background:var(--down)}

  .cam-head{display:flex;align-items:center;gap:8px;min-width:0}
  .cname{font-weight:650;font-size:var(--t-lg);white-space:nowrap;overflow:hidden;
         text-overflow:ellipsis;min-width:0}
  .dot{width:8px;height:8px;border-radius:50%;flex:0 0 auto;background:var(--muted)}
  .cam[data-state="live"] .dot{background:var(--live);box-shadow:0 0 0 3px #22c55e22}
  .cam[data-state="stalled"] .dot{background:var(--stall);box-shadow:0 0 0 3px #f59e0b22}
  .cam[data-state="connecting"] .dot,.cam[data-state="reconnecting"] .dot{background:var(--accent)}
  .cam[data-state="error"] .dot,.cam[data-state="down"] .dot,
  .cam[data-state="stopped"] .dot{background:var(--down)}
  .state{margin-left:auto;font-size:var(--t-xs);font-weight:700;text-transform:uppercase;
         letter-spacing:.5px;padding:3px 9px;border-radius:var(--r-pill);
         border:1px solid transparent;white-space:nowrap;flex:0 0 auto}
  .cam[data-state="live"] .state{color:var(--live);background:var(--live-dim);border-color:var(--live-line)}
  .cam[data-state="stalled"] .state{color:var(--stall);background:var(--stall-dim);border-color:var(--stall-line)}
  .cam[data-state="connecting"] .state,.cam[data-state="reconnecting"] .state{
       color:var(--accent);background:var(--accent-dim);border-color:var(--accent-line)}
  .cam[data-state="error"] .state,.cam[data-state="down"] .state,.cam[data-state="stopped"] .state{
       color:var(--down);background:var(--down-dim);border-color:var(--down-line)}
  .hrate{margin-left:auto;font-size:var(--t-sm);color:var(--text-dim);display:none;flex:0 0 auto}

  /* ---- flow: camera -> pipe -> cloud ---- */
  .flow{display:flex;align-items:center;gap:8px;flex:0 0 auto}
  .node{display:flex;flex-direction:column;align-items:center;gap:3px;width:46px;flex:0 0 auto;
        color:var(--muted)}
  .node svg{width:22px;height:22px}
  .node span{font-size:10px}
  .cam[data-state="live"] .cloudnode{color:var(--live)}
  .pipe{position:relative;flex:1;height:10px;border-radius:5px;overflow:hidden;
        border:1px solid var(--line-strong);
        background:linear-gradient(90deg,#101825,#1c2941 50%,#101825)}
  .cam[data-state="live"] .pipe{border-color:#1c5f38;box-shadow:inset 0 0 8px #22c55e1a}
  .pkt{position:absolute;top:50%;transform:translateY(-50%);width:12px;height:5px;border-radius:3px;
       background:var(--live);filter:drop-shadow(0 0 4px var(--live));
       animation:move 1.1s linear infinite;display:none}
  .pkt:nth-child(2){animation-delay:.37s}
  .pkt:nth-child(3){animation-delay:.73s}
  @keyframes move{from{left:-14px}to{left:100%}}
  .cam[data-state="live"] .pkt{display:block}
  .cam[data-state="stalled"] .pipe .pkt:first-child{display:block;left:44%;background:var(--stall);
       filter:drop-shadow(0 0 4px var(--stall));animation:pulse 1.3s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:.3}50%{opacity:1}}
  .cam[data-state="error"] .pipe,.cam[data-state="down"] .pipe,
  .cam[data-state="stopped"] .pipe{background:#2a0f14}
  /* Motion is the most expensive thing on screen; drop packets as density rises. */
  @media (prefers-reduced-motion: reduce){ .pkt{animation:none;left:44%} }

  /* ---- metrics ---- */
  .meta{display:grid;grid-template-columns:auto 1fr auto 1fr;gap:4px 16px;
        font-size:var(--t-sm);align-content:end;min-width:0;flex:0 0 auto}
  .meta b{color:var(--muted);font-weight:500;white-space:nowrap}
  .meta span{color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
             font-variant-numeric:tabular-nums}
  .grid[data-density="compact"] .cam{justify-content:center}
  .err{font-size:var(--t-xs);color:#fca5a5;overflow:hidden;text-overflow:ellipsis;
       white-space:nowrap;flex:0 0 auto}

  /* ---- actions ---- */
  .acts{display:flex;gap:6px;margin-top:auto;flex:0 0 auto}
  .acts button{padding:4px 10px;font-size:var(--t-xs)}

  /* ---- density: compact ---- */
  .grid[data-density="compact"] .cname{font-size:var(--t-base)}
  .grid[data-density="compact"] .node span{display:none}
  .grid[data-density="compact"] .node{width:22px}
  .grid[data-density="compact"] .cam{gap:7px;padding:10px 11px}
  .grid[data-density="compact"] .meta{grid-template-columns:auto 1fr auto 1fr}
  .grid[data-density="compact"] .meta > *:nth-child(n+5){display:none}
  .grid[data-density="compact"] .err{display:none}
  .grid[data-density="compact"] .pkt:nth-child(n+2){display:none}

  /* ---- density: mini ---- */
  .grid[data-density="mini"] .cam{gap:4px;padding:8px 10px;justify-content:center}
  .grid[data-density="mini"] .cname{font-size:var(--t-md)}
  .grid[data-density="mini"] .state,.grid[data-density="mini"] .flow,
  .grid[data-density="mini"] .meta,.grid[data-density="mini"] .err{display:none}
  .grid[data-density="mini"] .hrate{display:block}

  /* Actions become a hover/focus overlay below "full" so they cost no card height.
     :focus-within keeps them reachable by keyboard, not just by mouse. */
  .grid[data-density="compact"] .acts,.grid[data-density="mini"] .acts{
       position:absolute;inset:auto 0 0 0;padding:6px 8px;margin:0;justify-content:center;
       background:linear-gradient(180deg,#131a2600,#131a26f2 40%);
       opacity:0;transform:translateY(4px);pointer-events:none;
       transition:opacity var(--dur) var(--ease),transform var(--dur) var(--ease)}
  .grid[data-density="compact"] .cam:hover .acts,.grid[data-density="mini"] .cam:hover .acts,
  .grid[data-density="compact"] .cam:focus-within .acts,.grid[data-density="mini"] .cam:focus-within .acts{
       opacity:1;transform:none;pointer-events:auto}

  /* ---- skeleton (first paint, before /api/status answers) ---- */
  .sk{background:var(--surface-2);border:1px solid var(--line-soft);border-radius:var(--r-lg);
      position:relative;overflow:hidden}
  .sk::after{content:'';position:absolute;inset:0;
      background:linear-gradient(90deg,#ffffff00,#ffffff0d,#ffffff00);
      animation:shimmer 1.4s ease-in-out infinite}
  @keyframes shimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}

  /* ---- footer ---- */
  .foot{color:var(--muted);font-size:var(--t-xs);text-align:center;padding:6px 0 10px;
        flex:0 0 auto;display:flex;gap:10px;justify-content:center;align-items:center}
  .foot .sep{opacity:.4}
  .foot .warn{color:var(--stall)}

  /* ---- detail panel (mini/compact hide most metrics; clicking a card shows them) ---- */
  .backdrop{position:fixed;inset:0;background:#04070ccc;display:flex;align-items:center;
            justify-content:center;z-index:50;padding:24px}
  .detail{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--r-lg);
          box-shadow:var(--shadow-3);padding:18px 20px;width:min(440px,100%);max-height:100%;
          overflow:auto}
  .detail h3{margin:0 0 2px;font-size:var(--t-xl)}
  .detail .dmeta{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;font-size:var(--t-md);
                 margin-top:14px}
  .detail .dmeta b{color:var(--muted);font-weight:500}
  .detail .dmeta span{font-variant-numeric:tabular-nums;word-break:break-word}
  .detail .derr{margin-top:12px;font-size:var(--t-sm);color:#fca5a5;word-break:break-word}
  .detail .dacts{display:flex;gap:8px;margin-top:18px}
"""

# ---------------------------------------------------------------------------
DASH_KPI_HTML = r"""
  <div class="pills">
    <span class="kpi"><span class="dot" style="background:var(--live)"></span><b id="k-live">0</b>&nbsp;live</span>
    <span class="kpi"><span class="dot" style="background:var(--stall)"></span><b id="k-stall">0</b>&nbsp;stalled</span>
    <span class="kpi"><span class="dot" style="background:var(--down)"></span><b id="k-down">0</b>&nbsp;down</span>
  </div>
"""

KPI_CSS = r"""
  /* nowrap: a wrapped pill row would steal a whole card row from the grid */
  .pills{margin-left:auto;display:flex;gap:8px;flex-wrap:nowrap;min-width:0}
  .kpi{font-size:var(--t-sm);padding:5px 10px;border-radius:var(--r-pill);border:1px solid var(--line);
       background:var(--surface-2);display:flex;gap:6px;align-items:center;white-space:nowrap}
"""

DASH_GRID_HTML = r"""
  <div class="gridwrap"><div class="grid" id="grid"></div></div>
  <div class="foot" id="foot"><span class="spinner"></span> connecting…</div>
  <div class="backdrop hide" id="detailBack">
    <div class="detail" role="dialog" aria-modal="true" aria-labelledby="dTitle">
      <h3 id="dTitle"></h3>
      <span class="pill" id="dState"></span>
      <div class="dmeta" id="dMeta"></div>
      <div class="derr hide" id="dErr"></div>
      <div class="dacts">
        <button data-dact="restart">Restart</button>
        <button data-dact="stop">Stop</button>
        <button data-dact="start">Start</button>
        <button class="ghost" style="margin-left:auto" onclick="closeDetail()">Close</button>
      </div>
    </div>
  </div>
"""

# ---------------------------------------------------------------------------
DASH_JS = r"""
const CAM_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M2 7h11v8H2z"/><path d="M13 10l7-3v10l-7-3"/></svg>';
const CLOUD_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A3.5 3.5 0 0 1 17 18H7z"/></svg>';

/* Card tiers, widest/tallest first. fit() walks these in order and takes the first
   one whose full set of cards fits the space the grid actually has. Heights live here
   rather than in CSS so the measurement and the layout can never disagree. */
const TIERS=[
  {name:'full',    minW:300, maxW:430, h:208},
  {name:'compact', minW:208, maxW:300, h:112},
  {name:'mini',    minW:132, maxW:190, h:58},
];
const GAP=12, MIN_H=34;

function fmtRate(bps){
  let bits=(bps||0)*8; const u=['bps','Kbps','Mbps','Gbps']; let i=0;
  while(bits>=1000&&i<u.length-1){bits/=1000;i++;}
  return (i===0?bits.toFixed(0):bits.toFixed(1))+' '+u[i];
}
function fmtDur(s){
  if(s==null)return '—'; s=Math.floor(s);
  const h=Math.floor(s/3600),m=Math.floor(s%3600/60),ss=s%60;
  return h?`${h}h ${m}m`:(m?`${m}m ${ss}s`:`${ss}s`);
}
function rateOf(s){ return s.bytes_per_sec?fmtRate(s.bytes_per_sec):(s.live?'live':'—'); }

/* ---- keyed rendering -----------------------------------------------------
   The old build rebuilt grid.innerHTML on every 1.5s poll, which recreated every
   node and restarted the packet animations twice a second. Cards are now created
   once and only their changed text is written. */
const cards=new Map();
let LAST=[], LAST_KEY='', SEEDED=false, timer=null, openName=null;

function setText(el,v){ if(el.__v!==v){ el.__v=v; el.textContent=v; } }

function metaRow(parent,label){
  const b=document.createElement('b'); b.textContent=label;
  const s=document.createElement('span');
  parent.append(b,s); return s;
}

function createCard(name){
  const el=document.createElement('article');
  el.className='cam'; el.tabIndex=0; el.dataset.name=name;   // property, never interpolated HTML

  const head=document.createElement('div'); head.className='cam-head';
  const dot=document.createElement('span'); dot.className='dot';
  const nm=document.createElement('span'); nm.className='cname'; nm.textContent=name;
  const st=document.createElement('span'); st.className='state';
  const hr=document.createElement('span'); hr.className='hrate num';
  head.append(dot,nm,st,hr);

  const flow=document.createElement('div'); flow.className='flow';
  flow.innerHTML='<div class="node"><span>'+CAM_SVG+'</span><span>camera</span></div>'+
                 '<div class="pipe"><i class="pkt"></i><i class="pkt"></i><i class="pkt"></i></div>'+
                 '<div class="node cloudnode"><span>'+CLOUD_SVG+'</span><span>cloud</span></div>';

  const meta=document.createElement('div'); meta.className='meta';
  const refs={
    flow:   metaRow(meta,'flow'),
    uptime: metaRow(meta,'uptime'),
    real:   metaRow(meta,'realtime'),
    streamed:metaRow(meta,'streamed'),
    path:   metaRow(meta,'path'),
    retries:metaRow(meta,'retries'),
  };
  refs.flow.classList.add('rate');

  const err=document.createElement('div'); err.className='err';
  const acts=document.createElement('div'); acts.className='acts';
  acts.innerHTML='<button data-act="restart">Restart</button>'+
                 '<button data-act="stop">Stop</button>'+
                 '<button data-act="start">Start</button>';

  el.append(head,flow,meta,err,acts);
  const c={el,st,hr,err,...refs};
  cards.set(name,c);
  return c;
}

function updateCard(c,s){
  if(c.el.dataset.state!==s.state) c.el.dataset.state=s.state;  // only touch on change
  setText(c.st,s.state);
  setText(c.hr,rateOf(s));
  setText(c.flow,rateOf(s));
  setText(c.uptime,fmtDur(s.uptime_seconds));
  setText(c.real,s.speed_x!=null?s.speed_x.toFixed(2)+'x':'—');
  setText(c.streamed,fmtDur(s.media_seconds));
  setText(c.path,(s.output||'').split('/').pop());
  setText(c.retries,String(s.retry_count)+(s.dropped?' · '+s.dropped+' drop':''));
  const showErr=s.state!=='live'&&!!s.last_error;
  setText(c.err,showErr?s.last_error:'');
  c.err.style.display=showErr?'':'none';
}

function render(streams){
  const grid=document.getElementById('grid');
  if(!streams.length){
    cards.clear(); LAST=[]; LAST_KEY=''; SEEDED=true;
    grid.style.gridTemplateColumns='1fr'; grid.style.gridAutoRows='auto';
    grid.textContent='';
    const e=document.createElement('div');
    e.className='muted'; e.style.cssText='text-align:center;padding:40px 0';
    e.textContent='No cameras yet — add one from step 3.';
    grid.appendChild(e);
    return;
  }
  streams=streams.slice().sort((a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true}));
  const key=streams.map(s=>s.name).join('');
  const seen=new Set();

  for(const s of streams){
    seen.add(s.name);
    updateCard(cards.get(s.name)||createCard(s.name),s);
  }
  for(const [n,c] of [...cards]) if(!seen.has(n)){ c.el.remove(); cards.delete(n); }

  /* Re-append only when the membership actually changed — moving a node in the DOM
     restarts its CSS animations, so this must not run on every poll. */
  if(key!==LAST_KEY){
    grid.textContent='';   // clears the skeleton / empty state; cards re-append below
    SEEDED=true;
    for(const s of streams) grid.appendChild(cards.get(s.name).el);
    LAST_KEY=key;
  }
  LAST=streams;
  fit();
  if(openName) fillDetail();
}

/* ---- auto-density fitter -------------------------------------------------
   Measures the grid's own box (it is a flex child with overflow hidden, so its
   client size is exactly the space available) and picks the first tier where all
   N cards fit with no scrolling. */
function fit(){
  const grid=document.getElementById('grid');
  if(!grid) return;
  const n=LAST.length; if(!n) return;
  const W=grid.clientWidth, H=grid.clientHeight;
  if(W<=0||H<=0) return;   // hidden step — re-fit when it is shown

  const last=TIERS[TIERS.length-1];
  for(const t of TIERS){
    let cols=Math.max(1,Math.min(Math.floor((W+GAP)/(t.minW+GAP)),n));
    const rows=Math.ceil(n/cols);
    // Balance the rows: 8 cameras in 6 columns is 6+2: even it out to 4+4.
    cols=Math.max(1,Math.ceil(n/rows));
    if(rows*(t.h+GAP)-GAP<=H||t===last){
      // Cards keep their designed height; spare room becomes outer whitespace via the
      // centring below, which reads better than hollowed-out stretched cards. Only the
      // last tier may squeeze below t.h, and it scrolls only if even MIN_H won't fit.
      const room=Math.floor((H-(rows-1)*GAP)/rows);
      const h=Math.max(MIN_H,Math.min(room,t.h));
      const used=rows*(h+GAP)-GAP;
      grid.dataset.density=t.name;
      grid.dataset.scroll=room<MIN_H?'1':'0';
      grid.style.gridTemplateColumns=`repeat(${cols},minmax(0,${t.maxW}px))`;
      grid.style.gridAutoRows=h+'px';
      grid.style.alignContent=used<H-4?'center':'start';
      const d=document.getElementById('f-density');
      if(d) d.textContent=`${cols}×${rows} · ${t.name}`;
      return;
    }
  }
}

/* ---- detail panel (the mini tier hides most metrics) ---- */
function openDetail(name){ openName=name; fillDetail();
  document.getElementById('detailBack').classList.remove('hide'); }
function closeDetail(){ openName=null;
  document.getElementById('detailBack').classList.add('hide'); }
function fillDetail(){
  const s=LAST.find(x=>x.name===openName); if(!s){ closeDetail(); return; }
  document.getElementById('dTitle').textContent=s.name;
  const st=document.getElementById('dState');
  st.textContent=s.state;
  st.className='pill '+(s.state==='live'?'ok':s.state==='stalled'?'warn':
                        (s.state==='connecting'||s.state==='reconnecting')?'info':'bad');
  const rows=[['flow',rateOf(s)],['realtime',s.speed_x!=null?s.speed_x.toFixed(2)+'x':'—'],
    ['streamed',fmtDur(s.media_seconds)],['uptime',fmtDur(s.uptime_seconds)],
    ['source',s.input||'—'],['destination',s.output||'—'],
    ['retries',String(s.retry_count)],['dropped',String(s.dropped||0)]];
  const m=document.getElementById('dMeta'); m.textContent='';
  for(const [k,v] of rows){
    const b=document.createElement('b'); b.textContent=k;
    const sp=document.createElement('span'); sp.textContent=v;
    m.append(b,sp);
  }
  const e=document.getElementById('dErr');
  e.textContent=s.last_error||''; e.classList.toggle('hide',!s.last_error);
}

async function ctl(name,action){
  try{ await fetch(`/api/streams/${encodeURIComponent(name)}/${action}`,{method:'POST'}); }catch(e){}
  setTimeout(refresh,300);
}

function skeleton(){
  const grid=document.getElementById('grid');
  grid.dataset.density='full';
  grid.style.gridTemplateColumns='repeat(4,minmax(0,430px))';
  grid.style.gridAutoRows='208px';
  grid.innerHTML='<div class="sk"></div>'.repeat(4);
}

async function refresh(){
  const foot=document.getElementById('foot');
  try{
    const r=await fetch('/api/status'); const d=await r.json();
    const tgt=document.getElementById('target'); if(tgt) tgt.textContent='→ '+d.mediamtx;
    const set=(id,v)=>{const e=document.getElementById(id); if(e) e.textContent=v;};
    set('k-live',d.live); set('k-stall',d.stalled); set('k-down',d.down);
    render(d.streams);
    const t=new Date(d.timestamp*1000).toLocaleTimeString();
    const mk=(cls,txt)=>{const s=document.createElement('span'); if(cls)s.className=cls;
                         s.textContent=txt; return s;};
    const dens=mk('num',''); dens.id='f-density';
    foot.className='foot';
    foot.textContent='';
    foot.append(mk('',d.total+(d.total===1?' camera':' cameras')),mk('sep','·'),
                mk('','updated '+t),mk('sep','·'),dens);
    fit();   // populates #f-density, and re-runs now that the footer height is settled
  }catch(e){
    foot.className='foot warn';
    foot.textContent='connection lost — retrying…';
  }
}

function startDash(){
  if(timer) return;
  if(!SEEDED) skeleton();
  refresh();
  timer=setInterval(refresh,1500);
}
function stopDash(){ if(timer){ clearInterval(timer); timer=null; } }

/* ---- wiring (delegated, so nothing is interpolated into an onclick attribute) ---- */
document.addEventListener('click',e=>{
  const act=e.target.closest('button[data-act]');
  if(act){ e.stopPropagation(); ctl(act.closest('.cam').dataset.name,act.dataset.act); return; }
  const dact=e.target.closest('button[data-dact]');
  if(dact&&openName){ ctl(openName,dact.dataset.dact); return; }
  if(e.target.id==='detailBack'){ closeDetail(); return; }
  const cam=e.target.closest('.cam');
  if(cam) openDetail(cam.dataset.name);
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&openName) closeDetail();
  if((e.key==='Enter'||e.key===' ')&&e.target.classList&&e.target.classList.contains('cam')){
    e.preventDefault(); openDetail(e.target.dataset.name);
  }
});
/* Re-fit whenever the grid's box changes — window resize, maximize, or the wizard
   swapping steps. Observing the element beats window.resize for the last case. */
if(window.ResizeObserver){
  let raf=null;
  new ResizeObserver(()=>{ if(raf) cancelAnimationFrame(raf);
                           raf=requestAnimationFrame(()=>{raf=null;fit();}); })
    .observe(document.getElementById('grid'));
}else{
  window.addEventListener('resize',fit);
}
"""

# ---------------------------------------------------------------------------
DASHBOARD_HTML = (r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restreamer</title>
<link rel="icon" href='""" + FAVICON + r"""'>
<style>
""" + TOKENS_CSS + BASE_CSS + SPINNER_CSS + BRAND_CSS + KPI_CSS + DASH_CSS + r"""
  body{display:flex;flex-direction:column;overflow:hidden}
  header{flex:0 0 auto;background:var(--surface-1);border-bottom:1px solid var(--line);
         padding:12px 18px;display:flex;align-items:center;gap:14px;min-width:0}
  header h1{font-size:var(--t-lg);margin:0;font-weight:650;letter-spacing:.2px;white-space:nowrap}
  .sub{color:var(--muted);font-size:var(--t-sm);white-space:nowrap;overflow:hidden;
       text-overflow:ellipsis;min-width:0}
</style>
</head>
<body>
<header>
  <div class="brand">
    <img src='""" + LOGO_MARK + r"""' alt="">
    <h1>Restreamer</h1>
  </div>
  <span class="sub" id="target"></span>
""" + DASH_KPI_HTML + r"""
</header>
""" + DASH_GRID_HTML + r"""
<script>
""" + DASH_JS + r"""
startDash();
</script>
</body>
</html>
""")

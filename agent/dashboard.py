"""The dashboard HTML/CSS/JS as one self-contained string (no external assets,
works offline on the client box). Polls /api/status and animates real data flow."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RTSP Restreamer</title>
<style>
  :root{
    --bg:#0b0f17; --panel:#131a26; --panel2:#0f1520; --line:#223047;
    --text:#e6edf6; --muted:#8598b0; --live:#22c55e; --stall:#f59e0b;
    --down:#ef4444; --accent:#3b82f6;
  }
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
       background:var(--bg);color:var(--text)}
  header{position:sticky;top:0;z-index:5;background:linear-gradient(180deg,#0b0f17,#0b0f17ee);
         border-bottom:1px solid var(--line);padding:14px 20px;display:flex;
         align-items:center;gap:16px;flex-wrap:wrap}
  header h1{font-size:16px;margin:0;font-weight:650;letter-spacing:.2px}
  .sub{color:var(--muted);font-size:12px}
  .pills{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}
  .kpi{font-size:12px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);
       background:var(--panel);display:flex;gap:6px;align-items:center}
  .dot{width:8px;height:8px;border-radius:50%}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));
        gap:14px;padding:18px 20px}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:14px;
        padding:14px 15px;display:flex;flex-direction:column;gap:10px}
  .row{display:flex;align-items:center;gap:10px}
  .name{font-weight:650;font-size:15px}
  .state{margin-left:auto;font-size:11px;font-weight:650;text-transform:uppercase;
         letter-spacing:.4px;padding:3px 9px;border-radius:999px;border:1px solid transparent}
  .state.live{color:var(--live);background:#052e16;border-color:#14532d}
  .state.stalled{color:var(--stall);background:#3a2a06;border-color:#78500a}
  .state.connecting,.state.reconnecting{color:var(--accent);background:#0b2447;border-color:#123a72}
  .state.error,.state.down,.state.stopped{color:var(--down);background:#3b0d0d;border-color:#7a1d1d}

  /* flow visualization: camera -> pipe -> cloud */
  .flow{display:flex;align-items:center;gap:8px;padding:6px 2px}
  .node{display:flex;flex-direction:column;align-items:center;gap:4px;width:52px;flex:0 0 auto}
  .node svg{width:26px;height:26px}
  .node span{font-size:10px;color:var(--muted)}
  .pipe{position:relative;flex:1;height:10px;border-radius:6px;background:var(--panel2);
        overflow:hidden;border:1px solid var(--line)}
  .pipe .track{position:absolute;inset:0;opacity:.9}
  .pkt{position:absolute;top:50%;transform:translateY(-50%);width:12px;height:6px;
       border-radius:3px;background:var(--live);filter:drop-shadow(0 0 4px var(--live));
       animation:move 1.1s linear infinite}
  @keyframes move{from{left:-14px}to{left:100%}}
  .pipe.stalled .pkt{background:var(--stall);animation-play-state:paused;left:44%;
       filter:drop-shadow(0 0 4px var(--stall));animation:pulse 1.2s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}
  .pipe.down{background:#2a0f14}
  .cloud-icn{color:var(--muted)}
  .live .cloud-icn{color:var(--live)}

  .meta{display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;font-size:12px}
  .meta b{color:var(--muted);font-weight:500}
  .rate{font-variant-numeric:tabular-nums;font-weight:650}
  .err{font-size:11px;color:#fca5a5;word-break:break-word;min-height:0}
  .btns{display:flex;gap:6px;margin-top:2px}
  button{background:var(--panel2);color:var(--text);border:1px solid var(--line);
         border-radius:8px;padding:5px 11px;font-size:12px;cursor:pointer}
  button:hover{border-color:var(--accent)}
  .foot{color:var(--muted);font-size:11px;text-align:center;padding:8px 0 22px}
  a{color:var(--accent)}
</style>
</head>
<body>
<header>
  <h1>RTSP Restreamer</h1>
  <span class="sub" id="target"></span>
  <div class="pills">
    <span class="kpi"><span class="dot" style="background:var(--live)"></span><b id="k-live">0</b>&nbsp;live</span>
    <span class="kpi"><span class="dot" style="background:var(--stall)"></span><b id="k-stall">0</b>&nbsp;stalled</span>
    <span class="kpi"><span class="dot" style="background:var(--down)"></span><b id="k-down">0</b>&nbsp;down</span>
  </div>
</header>
<div class="grid" id="grid"></div>
<div class="foot" id="foot">connecting…</div>

<script>
const CAM_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M2 7h11v8H2z"/><path d="M13 10l7-3v10l-7-3"/></svg>';
const CLOUD_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A3.5 3.5 0 0 1 17 18H7z"/></svg>';

function fmtRate(bps){
  let bits=(bps||0)*8;
  const u=['bps','Kbps','Mbps','Gbps'];let i=0;
  while(bits>=1000&&i<u.length-1){bits/=1000;i++;}
  return (i===0?bits.toFixed(0):bits.toFixed(1))+' '+u[i];
}
function fmtMedia(s){
  if(!s)return '0s';s=Math.floor(s);
  const h=Math.floor(s/3600),m=Math.floor(s%3600/60),ss=s%60;
  return h?`${h}h ${m}m`:(m?`${m}m ${ss}s`:`${ss}s`);
}
function fmtUp(s){
  if(s==null)return '—';s=Math.floor(s);
  const h=Math.floor(s/3600),m=Math.floor(s%3600/60),ss=s%60;
  return h?`${h}h ${m}m`:(m?`${m}m ${ss}s`:`${ss}s`);
}
function pipeClass(st){
  if(st==='live')return '';
  if(st==='stalled')return 'stalled';
  return 'down';
}
function packets(st){
  if(st==='live')return '<span class="pkt"></span><span class="pkt" style="animation-delay:.37s"></span><span class="pkt" style="animation-delay:.73s"></span>';
  if(st==='stalled')return '<span class="pkt"></span>';
  return '';
}
function card(s){
  const cls=pipeClass(s.state);
  return `<div class="card ${s.state}" data-name="${s.name}">
    <div class="row"><span class="name">${s.name}</span>
      <span class="state ${s.state}">${s.state}</span></div>
    <div class="flow">
      <div class="node"><span class="cam-icn">${CAM_SVG}</span><span>camera</span></div>
      <div class="pipe ${cls}">${packets(s.state)}</div>
      <div class="node ${s.state==='live'?'live':''}"><span class="cloud-icn">${CLOUD_SVG}</span><span>cloud</span></div>
    </div>
    <div class="meta">
      <b>flow</b><span class="rate">${s.bytes_per_sec?fmtRate(s.bytes_per_sec):(s.live?'live':'—')}</span>
      <b>realtime</b><span>${s.speed_x!=null?s.speed_x.toFixed(2)+'x':'—'}</span>
      <b>streamed</b><span>${fmtMedia(s.media_seconds)}</span>
      <b>uptime</b><span>${fmtUp(s.uptime_seconds)}</span>
      <b>path</b><span>${(s.output||'').split('/').pop()}</span>
      <b>retries</b><span>${s.retry_count}${s.dropped?' · '+s.dropped+' drop':''}</span>
    </div>
    ${s.state!=='live'&&s.last_error?`<div class="err">${s.last_error}</div>`:''}
    <div class="btns">
      <button onclick="ctl('${s.name}','restart')">Restart</button>
      <button onclick="ctl('${s.name}','stop')">Stop</button>
      <button onclick="ctl('${s.name}','start')">Start</button>
    </div>
  </div>`;
}
async function ctl(name,action){
  try{await fetch(`/api/streams/${name}/${action}`,{method:'POST'});}catch(e){}
  setTimeout(refresh,300);
}
async function refresh(){
  try{
    const r=await fetch('/api/status');const d=await r.json();
    document.getElementById('target').textContent='→ '+d.mediamtx;
    document.getElementById('k-live').textContent=d.live;
    document.getElementById('k-stall').textContent=d.stalled;
    document.getElementById('k-down').textContent=d.down;
    document.getElementById('grid').innerHTML=d.streams.map(card).join('');
    const t=new Date(d.timestamp*1000).toLocaleTimeString();
    document.getElementById('foot').innerHTML=`${d.total} cameras · updated ${t}`;
  }catch(e){
    document.getElementById('foot').textContent='connection lost — retrying…';
  }
}
refresh();setInterval(refresh,1500);
</script>
</body>
</html>
"""

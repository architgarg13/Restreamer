"""Server-side health dashboard — one table of every allocated stream, live state,
bitrate, viewers, bound camera, uptime. Self-contained (inline CSS/JS)."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restreamer Server</title>
<style>
  :root{--bg:#0b0f17;--panel:#131a26;--panel2:#0f1520;--line:#223047;--text:#e6edf6;
    --muted:#8598b0;--live:#22c55e;--off:#ef4444;--rsv:#f59e0b;--accent:#3b82f6;}
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text)}
  header{position:sticky;top:0;background:#0b0f17ee;border-bottom:1px solid var(--line);
    padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
  header h1{font-size:16px;margin:0;font-weight:650}
  .kpis{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}
  .kpi{font-size:12px;padding:5px 11px;border-radius:999px;border:1px solid var(--line);background:var(--panel);display:flex;gap:6px;align-items:center}
  .dot{width:8px;height:8px;border-radius:50%}
  main{padding:18px 20px 50px}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
  th{color:var(--muted);font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.4px}
  tr:hover td{background:var(--panel)}
  .pill{font-size:11px;font-weight:650;padding:3px 9px;border-radius:999px;text-transform:uppercase;letter-spacing:.3px}
  .pill.live{color:var(--live);background:#052e16;border:1px solid #14532d}
  .pill.offline{color:var(--off);background:#3b0d0d;border:1px solid #7a1d1d}
  .pill.reserved{color:var(--rsv);background:#3a2a06;border:1px solid #78500a}
  .mono{font-variant-numeric:tabular-nums}
  .rate{font-weight:650}
  .muted{color:var(--muted)}
  .flow{display:inline-block;width:26px;height:8px;border-radius:5px;background:var(--panel2);position:relative;overflow:hidden;vertical-align:middle;margin-right:6px;border:1px solid var(--line)}
  .flow.on::after{content:"";position:absolute;top:1px;height:4px;width:8px;border-radius:2px;background:var(--live);animation:mv 1s linear infinite}
  @keyframes mv{from{left:-8px}to{left:26px}}
  .foot{color:var(--muted);font-size:11px;text-align:center;padding:16px}
  button{background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:4px 9px;font-size:12px;cursor:pointer}
  button:hover{border-color:var(--off);color:var(--off)}
</style>
</head>
<body>
<header>
  <h1>🛰 Restreamer Server</h1>
  <div class="kpis">
    <span class="kpi"><span class="dot" style="background:var(--live)"></span><b id="k-live">0</b> live</span>
    <span class="kpi"><span class="dot" style="background:var(--off)"></span><b id="k-off">0</b> offline</span>
    <span class="kpi"><span class="dot" style="background:var(--rsv)"></span><b id="k-rsv">0</b> reserved</span>
    <span class="kpi"><b id="k-total">0</b> total</span>
  </div>
</header>
<main>
  <table>
    <thead><tr>
      <th>Stream path</th><th>Camera</th><th>State</th><th>Bitrate</th>
      <th>Viewers</th><th>Source</th><th>Last seen</th><th>Age</th><th></th>
    </tr></thead>
    <tbody id="rows"></tbody>
  </table>
  <div class="foot" id="foot">loading…</div>
</main>
<script>
function rate(bps){let b=bps||0;const u=['bps','Kbps','Mbps','Gbps'];let i=0;
  while(b>=1000&&i<u.length-1){b/=1000;i++;}return (i?b.toFixed(1):b.toFixed(0))+' '+u[i];}
function ago(s){if(s==null)return '—';s=Math.floor(s);if(s<60)return s+'s';
  const m=Math.floor(s/60);if(m<60)return m+'m';const h=Math.floor(m/60);return h+'h '+(m%60)+'m';}
async function refresh(){
  try{
    const d=await (await fetch('/api/streams')).json();
    k('k-live',d.live);k('k-off',d.offline);k('k-rsv',d.reserved);k('k-total',d.total);
    document.getElementById('rows').innerHTML=d.streams.map(s=>{
      const on=s.state==='live';
      return `<tr>
        <td class="mono">${s.path}</td>
        <td>${s.camera_id||'<span class="muted">—</span>'}</td>
        <td><span class="pill ${s.state}">${s.state}</span></td>
        <td class="rate mono"><span class="flow ${on?'on':''}"></span>${on?rate(s.bitrate_bps):'—'}</td>
        <td class="mono">${s.readers}</td>
        <td class="muted">${s.source||'—'}</td>
        <td class="mono muted">${ago(s.last_seen_ago)}</td>
        <td class="mono muted">${ago(s.created_ago)}</td>
        <td><button onclick="del('${s.path}')">release</button></td>
      </tr>`;}).join('');
    document.getElementById('foot').textContent=`${d.total} streams · updated ${new Date(d.timestamp*1000).toLocaleTimeString()}`;
  }catch(e){document.getElementById('foot').textContent='connection lost — retrying…';}
}
function k(id,v){document.getElementById(id).textContent=v;}
async function del(p){if(!confirm('Release '+p+'? The camera will need a new /get_url.'))return;
  await fetch('/api/streams/'+p,{method:'DELETE'});refresh();}
refresh();setInterval(refresh,2000);
</script>
</body>
</html>
"""

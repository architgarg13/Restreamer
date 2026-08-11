"""Shared design tokens and base primitives for the wizard and the dashboard.

Both pages are self-contained inline-CSS strings (they must work offline on a client
box with no CDN), so the "design system" is a Python string both import instead of a
stylesheet they link. Keeping it here stops the two ``:root`` blocks from drifting.
"""

# --- tokens ----------------------------------------------------------------
# Dark base. Surfaces are layered (1 -> 3, back to front) rather than one flat panel,
# so cards read as elevated instead of outlined.
TOKENS_CSS = r"""
  :root{
    /* surfaces */
    --bg:#0a0e15; --surface-1:#0f1520; --surface-2:#131a26; --surface-3:#1a2333;
    --line:#223047; --line-soft:#1a2537; --line-strong:#2d3f5c;
    /* text */
    --text:#e6edf6; --text-dim:#a9bad0; --muted:#7d90a8;
    /* state */
    --live:#22c55e; --live-dim:#052e16; --live-line:#14532d;
    --stall:#f59e0b; --stall-dim:#3a2a06; --stall-line:#78500a;
    --down:#ef4444; --down-dim:#3b0d0d; --down-line:#7a1d1d;
    --accent:#3b82f6; --accent-dim:#0b2447; --accent-line:#1d4ed8;
    /* elevation */
    --shadow-1:0 1px 2px rgba(0,0,0,.4);
    --shadow-2:0 4px 14px rgba(0,0,0,.35), 0 1px 2px rgba(0,0,0,.4);
    --shadow-3:0 12px 32px rgba(0,0,0,.45), 0 2px 6px rgba(0,0,0,.4);
    /* type scale */
    --t-xs:11px; --t-sm:12px; --t-md:13px; --t-base:14px; --t-lg:16px; --t-xl:20px;
    /* geometry */
    --r-sm:8px; --r-md:10px; --r-lg:14px; --r-pill:999px;
    --gap:12px;
    /* motion */
    --dur-fast:120ms; --dur:200ms; --ease:cubic-bezier(.22,1,.36,1);
    --font:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
    --mono:ui-monospace,'Cascadia Mono','Segoe UI Mono',Menlo,monospace;
  }
"""

# --- base primitives shared by both pages ----------------------------------
BASE_CSS = r"""
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;font-family:var(--font);background:var(--bg);color:var(--text);
       font-size:var(--t-base);-webkit-font-smoothing:antialiased}

  /* Every number in the UI is polled and rewritten twice a second — proportional
     digits make the whole grid jitter, so all metrics are tabular. */
  .num,.rate,.kpi b{font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}

  button{font-family:inherit;background:var(--surface-3);color:var(--text);
         border:1px solid var(--line);border-radius:var(--r-sm);padding:6px 12px;
         font-size:var(--t-sm);font-weight:600;cursor:pointer;
         transition:border-color var(--dur-fast),background var(--dur-fast),transform var(--dur-fast)}
  button:hover:not(:disabled){border-color:var(--line-strong);background:#22304a}
  button:active:not(:disabled){transform:translateY(1px)}
  button:disabled{opacity:.45;cursor:default}
  button.primary{background:var(--accent);border-color:transparent;color:#fff}
  button.primary:hover:not(:disabled){background:#2f74e8;border-color:transparent}
  button.ok{background:var(--live);border-color:transparent;color:#04240f}
  button.ok:hover:not(:disabled){background:#2ad46a;border-color:transparent}
  button.ghost{background:var(--surface-1)}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:var(--r-sm)}

  .pill{font-size:var(--t-xs);font-weight:700;padding:3px 9px;border-radius:var(--r-pill);
        text-transform:uppercase;letter-spacing:.5px;border:1px solid transparent;white-space:nowrap}
  .pill.ok{color:var(--live);background:var(--live-dim);border-color:var(--live-line)}
  .pill.bad{color:var(--down);background:var(--down-dim);border-color:var(--down-line)}
  .pill.warn{color:var(--stall);background:var(--stall-dim);border-color:var(--stall-line)}
  .pill.info{color:var(--accent);background:var(--accent-dim);border-color:var(--accent-line)}

  .muted{color:var(--muted);font-size:var(--t-md)}
  .hide{display:none !important}
  a{color:var(--accent)}

  /* Thin scrollbars for the few places scrolling survives (long forms, not the grid). */
  *::-webkit-scrollbar{width:10px;height:10px}
  *::-webkit-scrollbar-thumb{background:var(--line);border-radius:var(--r-pill);
       border:3px solid transparent;background-clip:content-box}
  *::-webkit-scrollbar-thumb:hover{background:var(--line-strong);background-clip:content-box}
  *::-webkit-scrollbar-track{background:transparent}

  @media (prefers-reduced-motion: reduce){
    *,*::before,*::after{animation-duration:.001ms !important;animation-iteration-count:1 !important;
                         transition-duration:.001ms !important}
  }
"""

# --- brand lockup -----------------------------------------------------------
# The mark is a dark rounded tile, so it sits flush on the UI surface without a
# plate behind it. Sized in em so it tracks the header's font size.
BRAND_CSS = r"""
  .brand{display:flex;align-items:center;gap:10px;min-width:0;flex:0 0 auto}
  .brand img{width:32px;height:32px;border-radius:8px;display:block;flex:0 0 auto}
  .brand .wordmark{font-size:var(--t-lg);font-weight:650;letter-spacing:.2px;white-space:nowrap}
  .brand .by{font-size:10px;color:var(--muted);white-space:nowrap;align-self:flex-end;
             padding-bottom:3px;letter-spacing:.3px}
"""

SPINNER_CSS = r"""
  .spinner{width:16px;height:16px;border:2px solid var(--line);border-top-color:var(--accent);
           border-radius:50%;display:inline-block;animation:spin .9s linear infinite;
           vertical-align:middle}
  @keyframes spin{to{transform:rotate(360deg)}}
"""

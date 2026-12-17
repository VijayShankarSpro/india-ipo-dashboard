import html
import re
from datetime import datetime, timezone, timedelta
from io import StringIO
import pandas as pd
import requests
import yfinance as yf

IST = timezone(timedelta(hours=5, minutes=30))
NOW_STR = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")

# 1. Fetch Nifty 50 (1-Month Trend for Market Context)
try:
    nifty = yf.Ticker("^NSEI").history(period="1mo")
    nifty_1m = round(((nifty["Close"].iloc[-1] - nifty["Close"].iloc[0]) / nifty["Close"].iloc[0]) * 100, 2)
except Exception:
    nifty_1m = 0.0

# 2. Scrape Live IPO + GMP Table from InvestorGain
URL = "https://www.investorgain.com/report/ipo-gmp-live/331/"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
r = requests.get(URL, headers=headers, timeout=20)
r.raise_for_status()

tables = pd.read_html(StringIO(r.text))
df = tables[0].copy()

df.columns = [re.sub(r"[▲▼🔥]+", "", str(c)).strip() for c in df.columns]
df = df.dropna(how="all").reset_index(drop=True)

def first_num(val):
    if pd.isna(val):
        return 0.0
    m = re.search(r"-?\d+(?:\.\d+)?", str(val).replace(",", ""))
    return float(m.group()) if m else 0.0

def clean_cell(val):
    if pd.isna(val):
        return "-"
    s = str(val).strip()
    return "-" if s.lower() in ["", "nan", "none"] else s

rows_html = []
total_ipos = 0
consider_count = 0
watch_count = 0

for _, row in df.iterrows():
    name = clean_cell(row.get("Name"))
    if name == "-":
        continue
    total_ipos += 1

    price_str = clean_cell(row.get("Price (₹)", row.get("Price")))
    gmp_str = clean_cell(row.get("GMP"))
    est_str = clean_cell(row.get("Est Listing"))
    sub_str = clean_cell(row.get("Sub"))
    open_dt = clean_cell(row.get("Open"))
    close_dt = clean_cell(row.get("Close"))
    listing_dt = clean_cell(row.get("Listing"))
    size_str = clean_cell(row.get("IPO Size"))

    price_val = first_num(price_str)
    gmp_val = first_num(gmp_str)
    sub_val = first_num(sub_str)

    gmp_pct = round((gmp_val / price_val) * 100, 1) if price_val > 0 else 0.0
    est_val = first_num(est_str)
    if est_val == 0 and price_val > 0:
        est_val = round(price_val + gmp_val, 2)
    est_display = f"₹{est_val:g}" if est_val > 0 else est_str
    price_display = f"₹{price_val:g}" if price_val > 0 else price_str

    # Verdict logic combining GMP %, subscription, and Nifty 1M trend
    if gmp_pct >= 20 and (sub_val >= 5 or sub_val == 0) and nifty_1m >= -3:
        verdict_key = "consider"
        badge_cls = "badge-green"
        verdict = "Consider"
        consider_count += 1
    elif gmp_pct >= 10:
        verdict_key = "watch"
        badge_cls = "badge-amber"
        verdict = "Watch QIB"
        watch_count += 1
    else:
        verdict_key = "avoid"
        badge_cls = "badge-red"
        verdict = "Avoid / Risky"

    prompt_text = (
        f"Analyze the Indian IPO for {name}. "
        f"Issue Price: {price_display}, Live GMP: {gmp_str} ({gmp_pct}%), "
        f"Estimated Listing: {est_display}, Subscription: {sub_str}, "
        f"Dates: {open_dt} to {close_dt} (Listing: {listing_dt}), Nifty 50 1M: {nifty_1m}%. "
        f"Give me a concise breakdown of: 1) Company profile & business model, "
        f"2) Valuation & fundamentals vs sector peers, 3) Key risks & OFS/fresh issue context, "
        f"and 4) Whether to consider applying for listing gains or long-term."
    )
    safe_prompt_attr = html.escape(prompt_text, quote=True)
    safe_name = html.escape(name)

    gmp_color = "pos" if gmp_pct > 0 else ("neg" if gmp_pct < 0 else "neutral")

    rows_html.append(f"""
      <tr data-verdict="{verdict_key}">
        <td class="name-col">
          <div class="ipo-title">{safe_name}</div>
          <div class="ipo-meta">Size: {html.escape(size_str)} &bull; List: {html.escape(listing_dt)}</div>
        </td>
        <td data-sort="{price_val}">{html.escape(price_display)}</td>
        <td data-sort="{gmp_pct}">
          <span class="{gmp_color} fw-600">{html.escape(gmp_str)}</span>
          <span class="pill-pct {gmp_color}">{gmp_pct:+.1f}%</span>
        </td>
        <td data-sort="{est_val}" class="fw-600">{html.escape(est_display)}</td>
        <td data-sort="{sub_val}">{html.escape(sub_str)}</td>
        <td>
          <div class="date-range">{html.escape(open_dt)} → {html.escape(close_dt)}</div>
        </td>
        <td><span class="badge {badge_cls}">{verdict}</span></td>
        <td>
          <button
            type="button"
            class="gemini-btn"
            data-prompt="{safe_prompt_attr}"
            onclick="askGemini(this)"
            title="Copies IPO details & opens Gemini">
            ✦ Ask Gemini
          </button>
        </td>
      </tr>
    """)

nifty_cls = "pos" if nifty_1m >= 0 else "neg"

page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="refresh" content="1800" />
  <title>India IPO & GMP Intelligence Dashboard</title>
  <style>
    :root {{
      --bg: #070b14;
      --surface: rgba(17, 24, 39, 0.85);
      --surface-hover: rgba(30, 41, 59, 0.9);
      --border: rgba(148, 163, 184, 0.16);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --green: #34d399;
      --amber: #fbbf24;
      --red: #f87171;
    }}
    * {{ box-sizing: border-box; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
    body {{
      margin: 0;
      min-height: 100vh;
      color: var(--text);
      background:
        radial-gradient(circle at 12% 10%, rgba(56, 189, 248, 0.14), transparent 36%),
        radial-gradient(circle at 88% 8%, rgba(129, 140, 248, 0.15), transparent 38%),
        var(--bg);
      padding: 28px 18px 48px;
    }}
    .wrap {{ max-width: 1340px; margin: 0 auto; }}
    .hero {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
      gap: 16px; padding: 22px 26px; border-radius: 20px;
      background: linear-gradient(135deg, rgba(30, 41, 59, 0.85), rgba(15, 23, 42, 0.9));
      border: 1px solid var(--border); backdrop-filter: blur(12px); margin-bottom: 22px;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
    }}
    .hero h1 {{
      margin: 0; font-size: clamp(1.4rem, 2.5vw, 2rem);
      background: linear-gradient(90deg, #ffffff, #7dd3fc, #c4b5fd);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }}
    .hero p {{ margin: 6px 0 0; color: var(--muted); font-size: 0.9rem; }}
    .gemini-top-btn {{
      display: inline-flex; align-items: center; gap: 8px; padding: 11px 18px;
      border-radius: 12px; text-decoration: none; font-weight: 600; font-size: 0.92rem;
      color: #090d16; background: linear-gradient(135deg, #7dd3fc, #a5b4fc);
      box-shadow: 0 8px 24px rgba(125, 211, 252, 0.25); transition: transform 0.15s ease, filter 0.15s ease;
    }}
    .gemini-top-btn:hover {{ transform: translateY(-1px); filter: brightness(1.06); }}

    .grid-kpis {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px; margin-bottom: 20px;
    }}
    .kpi {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
      padding: 18px 20px; backdrop-filter: blur(10px);
    }}
    .kpi-label {{ color: var(--muted); font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.05em; }}
    .kpi-num {{ font-size: 1.75rem; font-weight: 700; margin-top: 6px; }}

    .toolbar {{
      display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between;
      align-items: center; margin-bottom: 16px;
    }}
    .search-box {{
      flex: 1 1 260px; padding: 11px 16px; border-radius: 12px;
      border: 1px solid var(--border); background: var(--surface); color: var(--text);
      font-size: 0.95rem; outline: none;
    }}
    .search-box:focus {{ border-color: var(--accent); }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .chip {{
      padding: 8px 14px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--surface); color: var(--muted); font-size: 0.85rem;
      font-weight: 600; cursor: pointer; transition: all 0.15s ease;
    }}
    .chip.active, .chip:hover {{ color: var(--text); border-color: var(--accent); background: rgba(56, 189, 248, 0.14); }}

    .card-table {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 18px; overflow-x: auto; box-shadow: 0 16px 40px rgba(0, 0, 0, 0.35);
    }}
    table {{ width: 100%; border-collapse: collapse; min-width: 980px; }}
    th {{
      padding: 14px 16px; text-align: left; font-size: 0.78rem; text-transform: uppercase;
      letter-spacing: 0.06em; color: var(--muted); background: rgba(15, 23, 42, 0.95);
      border-bottom: 1px solid var(--border); cursor: pointer; user-select: none;
    }}
    th:hover {{ color: var(--text); }}
    td {{ padding: 14px 16px; border-bottom: 1px solid rgba(148, 163, 184, 0.08); font-size: 0.9rem; vertical-align: middle; }}
    tbody tr:hover {{ background: var(--surface-hover); }}
    .ipo-title {{ font-weight: 650; color: var(--text); font-size: 0.95rem; }}
    .ipo-meta {{ font-size: 0.78rem; color: var(--muted); margin-top: 3px; }}
    .date-range {{ font-size: 0.85rem; color: #cbd5e1; }}
    .fw-600 {{ font-weight: 600; }}
    .pos {{ color: var(--green); }}
    .neg {{ color: var(--red); }}
    .neutral {{ color: var(--muted); }}
    .pill-pct {{
      display: inline-block; margin-left: 6px; padding: 2px 7px; border-radius: 6px;
      font-size: 0.76rem; font-weight: 600; background: rgba(148, 163, 184, 0.12);
    }}
    .badge {{
      display: inline-block; padding: 5px 11px; border-radius: 999px;
      font-size: 0.78rem; font-weight: 650; white-space: nowrap;
    }}
    .badge-green {{ background: rgba(52, 211, 153, 0.16); color: var(--green); border: 1px solid rgba(52, 211, 153, 0.35); }}
    .badge-amber {{ background: rgba(251, 191, 36, 0.16); color: var(--amber); border: 1px solid rgba(251, 191, 36, 0.35); }}
    .badge-red {{ background: rgba(248, 113, 113, 0.16); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.35); }}

    .gemini-btn {{
      padding: 8px 12px; border-radius: 10px; border: 1px solid rgba(129, 140, 248, 0.45);
      background: rgba(129, 140, 248, 0.15); color: #c7d2fe; font-weight: 600;
      font-size: 0.8rem; cursor: pointer; white-space: nowrap; transition: all 0.15s ease;
    }}
    .gemini-btn:hover {{ background: rgba(129, 140, 248, 0.3); color: #ffffff; transform: translateY(-1px); }}

    .toast {{
      position: fixed; bottom: 22px; right: 22px; z-index: 999;
      background: #1e293b; color: #f8fafc; border: 1px solid #38bdf8;
      padding: 12px 18px; border-radius: 12px; font-size: 0.88rem;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.5); opacity: 0; pointer-events: none;
      transition: opacity 0.2s ease;
    }}
    .toast.show {{ opacity: 1; }}
    footer {{
      margin-top: 24px; color: var(--muted); font-size: 0.82rem;
      text-align: center; line-height: 1.5;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <div>
        <h1>Indian IPO &amp; GMP Intelligence</h1>
        <p>Live auto-refreshed tracker &bull; Last synced: <strong>{NOW_STR}</strong></p>
      </div>
      <a class="gemini-top-btn" href="https://gemini.google.com/app" target="_blank" rel="noopener noreferrer">
        ✦ Open Gemini Chat
      </a>
    </section>

    <section class="grid-kpis">
      <div class="kpi">
        <div class="kpi-label">Tracked IPOs</div>
        <div class="kpi-num">{total_ipos}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Nifty 50 (1M Move)</div>
        <div class="kpi-num {nifty_cls}">{nifty_1m:+.2f}%</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Consider Signals</div>
        <div class="kpi-num pos">{consider_count}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Watch QIB</div>
        <div class="kpi-num" style="color: var(--amber);">{watch_count}</div>
      </div>
    </section>

    <section class="toolbar">
      <input type="search" id="searchInput" class="search-box" placeholder="Search company name or dates..." oninput="applyFilters()" />
      <div class="chips" id="filterChips">
        <button class="chip active" data-filter="all" onclick="setFilter('all', this)">All</button>
        <button class="chip" data-filter="consider" onclick="setFilter('consider', this)">Consider</button>
        <button class="chip" data-filter="watch" onclick="setFilter('watch', this)">Watch QIB</button>
        <button class="chip" data-filter="avoid" onclick="setFilter('avoid', this)">Avoid / Risky</button>
      </div>
    </section>

    <section class="card-table">
      <table id="ipoTable">
        <thead>
          <tr>
            <th onclick="sortTable(0)">Company ↕</th>
            <th onclick="sortTable(1)">Issue Price ↕</th>
            <th onclick="sortTable(2)">Live GMP ↕</th>
            <th onclick="sortTable(3)">Est. Listing ↕</th>
            <th onclick="sortTable(4)">Subscription ↕</th>
            <th onclick="sortTable(5)">Window ↕</th>
            <th onclick="sortTable(6)">Verdict ↕</th>
            <th>AI Research</th>
          </tr>
        </thead>
        <tbody>
          {''.join(rows_html)}
        </tbody>
      </table>
    </section>

    <footer>
      GMP is unofficial and unregulated; always verify official exchange subscription figures, RHP/DRHP fundamentals, and your risk tolerance.<br/>
      Tip: Clicking <strong>✦ Ask Gemini</strong> copies the IPO summary prompt to your clipboard so you can paste it straight into Gemini.
    </footer>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    let activeFilter = "all";
    let sortDir = {{}};

    function showToast(msg) {{
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      clearTimeout(window._toastTimer);
      window._toastTimer = setTimeout(() => el.classList.remove("show"), 3600);
    }}

    function setFilter(filter, btn) {{
      activeFilter = filter;
      document.querySelectorAll("#filterChips .chip").forEach(c => c.classList.remove("active"));
      btn.classList.add("active");
      applyFilters();
    }}

    function applyFilters() {{
      const q = document.getElementById("searchInput").value.toLowerCase().trim();
      document.querySelectorAll("#ipoTable tbody tr").forEach(tr => {{
        const matchesFilter = activeFilter === "all" || tr.dataset.verdict === activeFilter;
        const matchesText = !q || tr.innerText.toLowerCase().includes(q);
        tr.style.display = (matchesFilter && matchesText) ? "" : "none";
      }});
    }}

    function sortTable(colIdx) {{
      const tbody = document.querySelector("#ipoTable tbody");
      const rows = Array.from(tbody.querySelectorAll("tr"));
      const asc = !sortDir[colIdx];
      sortDir[colIdx] = asc;

      rows.sort((a, b) => {{
        const cellA = a.children[colIdx];
        const cellB = b.children[colIdx];
        const numA = parseFloat(cellA.dataset.sort);
        const numB = parseFloat(cellB.dataset.sort);
        if (!isNaN(numA) && !isNaN(numB)) {{
          return asc ? numA - numB : numB - numA;
        }}
        const txtA = cellA.innerText.trim().toLowerCase();
        const txtB = cellB.innerText.trim().toLowerCase();
        return asc ? txtA.localeCompare(txtB) : txtB.localeCompare(txtA);
      }});

      rows.forEach(r => tbody.appendChild(r));
    }}

    async function askGemini(btn) {{
      const prompt = btn.getAttribute("data-prompt") || "";
      try {{
        await navigator.clipboard.writeText(prompt);
        showToast("IPO prompt copied! Paste (Ctrl+V / Cmd+V) in Gemini.");
      }} catch (e) {{
        showToast("Opening Gemini — ask about this IPO's company profile & details.");
      }}
      window.open("https://gemini.google.com/app", "_blank", "noopener,noreferrer");
    }}
  </script>
</body>
</html>
"""

with open("index.html", "w", encoding="utf-8") as f:
    f.write(page_html)
print("Successfully generated styled index.html with Gemini integration.")

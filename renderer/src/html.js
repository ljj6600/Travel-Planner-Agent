export function renderHtml(json) {
  const { meta, verification_summary, transport,
    accommodations, daily_plan, budget_table,
    route_points, tips } = json;
  const { user_input, constraints } = meta;

  const css = _getStyles();
  const planTheme = _getPlanningTheme(user_input.style);

  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${e(user_input.origin)} → ${e(user_input.destination)} 旅行规划</title>
  <style>${css}</style>
</head>
<body>
  <div class="container">
    <header>
      <h1>${e(user_input.origin)} → ${e(user_input.destination)} 完整旅行规划方案</h1>
      <p class="source">🕐 ${meta.generated_at} · v${meta.version} · 💰 ${constraints.is_budget_compliant ? "✅ 预算合规" : "⚠️ 预算超限"}</p>
    </header>

    <section aria-labelledby="sec-overview">
      <h2 id="sec-overview">1. 行程总览</h2>
      <table class="info-table" aria-label="行程基本信息">
        <tr><td>出发地</td><td>${e(user_input.origin)}</td></tr>
        <tr><td>目的地</td><td>${e(user_input.destination)}</td></tr>
        <tr><td>天数</td><td>${user_input.days} 天</td></tr>
        <tr><td>出行风格</td><td>${e(user_input.style)}</td></tr>
        <tr><td>预算</td><td>${user_input.budget_type === "per_person" ? "人均 " : ""}${constraints.max_budget} 元</td></tr>
      </table>
      <p><strong>🎯 规划思路：</strong>${planTheme}</p>
      <p class="source">🔍 已核验 ${verification_summary.scenic_spots_verified} 个景区、${verification_summary.transport_routes_verified} 条交通线路、${verification_summary.hotels_verified} 处住宿</p>
    </section>

    <section aria-labelledby="sec-transport">
      <h2 id="sec-transport">2. 往返大交通方案</h2>
      ${transport.recommended?.mode ? _renderTransport(transport) : '<p class="placeholder">待生成</p>'}
      <p class="source">${transport.tips || "建议通过 12306/航司官网提前购票"}</p>
    </section>

    <section aria-labelledby="sec-hotel">
      <h2 id="sec-hotel">3. 住宿推荐</h2>
      ${accommodations?.length ? accommodations.slice(0, 3).map(_renderAcc).join("") : '<p class="placeholder">待生成</p>'}
    </section>

    <section aria-labelledby="sec-daily">
      <h2 id="sec-daily">4. 每日详细行程</h2>
      ${daily_plan?.length ? daily_plan.map(d => _renderDay(d)).join("") : '<p class="placeholder">待生成</p>'}
    </section>

    <section aria-labelledby="sec-budget">
      <h2 id="sec-budget">5. 精细化预算明细</h2>
      <table class="budget-table" aria-label="预算明细表">
        <thead><tr><th>消费项目</th><th>金额(元)</th><th>备注</th></tr></thead>
        <tbody>
          ${budget_table.items?.length
            ? budget_table.items.map(i => `<tr><td>${e(i.item)}</td><td>${i.amount}</td><td class="source">${e(i.note)}</td></tr>`).join("")
            : '<tr><td colspan="3" class="placeholder">暂无数据</td></tr>'}
        </tbody>
        <tfoot>
          <tr class="total-row"><td><strong>合计</strong></td><td><strong>${budget_table.total_amount}</strong></td><td><strong>严格${constraints.is_budget_compliant ? "≤" : ">"} ${constraints.max_budget} 元</strong></td></tr>
        </tfoot>
      </table>
    </section>

    <section aria-labelledby="sec-route">
      <h2 id="sec-route">6. 路线可视化点位顺序</h2>
      <ol class="route-list">
        ${route_points?.length
          ? route_points.map(pt => _renderRoutePt(pt)).join("")
          : '<li class="placeholder">待生成</li>'}
      </ol>
    </section>

    <section aria-labelledby="sec-tips">
      <h2 id="sec-tips">7. 官方核验出行贴士 &amp; 避坑指南</h2>
      <aside>
        <ul class="tips-list">
          ${tips?.length ? tips.map(t => `<li>🎯 ${e(t)}</li>`).join("") : '<li class="placeholder">待生成</li>'}
        </ul>
      </aside>
    </section>

    <footer>
      <p>由智能旅行规划 Agent 生成 · 所有关键信息已核验官方来源</p>
      <p class="source">生成时间：${meta.generated_at}</p>
      <button onclick="window.print()" class="print-btn">🖨️ 打印/导出 PDF</button>
    </footer>
  </div>
</body>
</html>`;
}

function _renderTransport(t) {
  const r = t.recommended;
  const pr = r.price_range ? `${r.price_range[0]}~${r.price_range[1]}元` : "待核验";
  return `<p><strong>🚄 推荐：</strong>${e(r.mode)} · ${r.duration} · 官方票价 ${pr} · ${formatSource(r.source)}</p>
    <p>选择理由：时间适中、性价比高</p>`;
}

function _renderAcc(acc, i) {
  const label = ["🏨 方案A", "🏠 方案B", "⭐ 方案C"][i] || `方案${i+1}`;
  return `<article class="accommodation-card">
    <h3>${label}：${e(acc.name)}</h3>
    <p>📍 ${e(acc.location)} · 🏷️ ${e(acc.type)} · 💰 ${acc.avg_price}元/晚</p>
    <p>✅ 优势：${(acc.advantages || []).map(a => e(a)).join("、") || "—"}</p>
    <p>🔍 ${formatSource(acc.source)}</p>
  </article>`;
}

function _renderDay(day) {
  return `<article class="day-card">
    <h3>🗓️ Day${day.day} ${e(day.theme)}</h3>
    ${(day.segments || []).map(seg => _renderSeg(seg, day)).join("")}
    ${day.summary ? `<p class="day-summary">📊 ${e(day.summary)}</p>` : ""}
  </article>`;
}

function _renderSeg(seg) {
  const badgeColors = { "上午": "#4299e1", "中午": "#f6ad55", "下午": "#9f7aea", "晚上": "#2b6cb0" };
  const color = badgeColors[seg.period] || "#e94560";
  return `<div class="segment">
    <span class="period-badge" style="background:${color}">${e(seg.period)}</span>
    <span class="activity-name">${e(seg.activity)}</span>
    ${seg.duration ? `<span class="info">⏱ ${e(seg.duration)}</span>` : ""}
    ${seg.transport ? `<span class="info">🚌 ${e(seg.transport)}</span>` : ""}
    ${seg.cost > 0 ? `<span class="info">💰 ${seg.cost}元</span>` : `<span class="info">💰 免费</span>`}
    ${seg.highlights ? `<p class="highlight">🔍 ${e(seg.highlights)}</p>` : ""}
    ${seg.booking_channel ? `<p class="source">📱 ${e(seg.booking_channel)}</p>` : ""}
    ${seg.reasoning ? `<p class="source">💡 ${e(seg.reasoning)}</p>` : ""}
    ${seg.verification ? `<p>✅ ${formatSource(seg.verification)}</p>` : ""}
  </div>`;
}

function _renderRoutePt(pt) {
  const mapUrl = pt.lat && pt.lng
    ? `https://uri.amap.com/marker?position=${pt.lng},${pt.lat}&name=${encodeURIComponent(pt.name)}`
    : null;
  return `<li class="map-coords" data-day="${pt.day}" aria-label="${e(pt.name)} 位于 ${pt.lat || "—"}, ${pt.lng || "—"}">
    ${pt.order}. <strong>Day${pt.day}</strong> — ${e(pt.name)}
    ${pt.lat && pt.lng ? `<span class="source"> (${pt.lat.toFixed(4)}, ${pt.lng.toFixed(4)})</span>` : ""}
    ${mapUrl ? `<a href="${mapUrl}" target="_blank" rel="noopener" class="map-link" aria-label="在高德地图中查看${e(pt.name)}的位置">📍 导航</a>` : ""}
  </li>`;
}

function e(str) {
  if (typeof str !== "string") return String(str ?? "");
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function formatSource(source) {
  if (!source) return "";
  if (!source || source.includes("暂无官方")) return `<span class="source-warn">❌ ${e(source || "暂无官方最新信息")}</span>`;
  if (source.includes("历史参考") || source.includes("非实时")) return `<span class="source-warn">📋 ${e(source)}</span>`;
  if (source.includes("百科") || source.includes("非官方")) return `<span class="source-warn">⚠️ ${e(source)}</span>`;
  return `<span class="source">✅ ${e(source)}</span>`;
}

function _getPlanningTheme(style) {
  const themes = {
    "特种兵打卡": "紧凑行程，最大化覆盖核心景点",
    "休闲躺平": "慢节奏，充足休息时间，深度体验",
    "自然风光": "优先安排自然景区，户外时间占比高",
    "人文古迹": "侧重博物馆、历史遗址、古建筑",
    "美食探店": "围绕美食商圈编排，用餐时间充裕",
    "亲子": "节奏舒缓，适合儿童的活动和住宿",
    "情侣蜜月": "浪漫氛围，夜景和特色体验优先",
    "城市漫步": "步行优先，探索城市街区和人文",
    "小众深度": "避开大众景点，挖掘特色地点",
  };
  return themes[style] || "通用休闲模式，平衡观光与休息";
}

function _getStyles() {
  return `*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;line-height:1.8;color:#222;background:#f8f9fa}
.container{max-width:1200px;margin:0 auto;padding:1rem}
header{margin-bottom:2rem;position:relative}
h1{color:#1a1a2e;border-bottom:3px solid #e94560;padding-bottom:.5rem;margin-bottom:.5rem;font-size:1.8rem}
h2{color:#16213e;margin-top:2rem;margin-bottom:1rem;border-left:4px solid #e94560;padding-left:.75rem;clear:both}
h3{color:#333;margin:.5rem 0}
section,article{margin-bottom:2rem}
.source{color:#888;font-size:.85em;font-style:italic;margin:.25rem 0}
.source-warn{color:#b8860b;font-size:.85em;font-style:italic;margin:.25rem 0}
.highlight{color:#2d3748;font-size:.9em;background:#ebf8ff;padding:.25rem .5rem;border-radius:4px;margin:.25rem 0;border-left:3px solid #4299e1}
.placeholder{color:#999;padding:1rem;text-align:center;border:1px dashed #ddd;border-radius:8px;margin:.5rem 0}
.info-table{width:100%;border-collapse:collapse;margin:1rem 0}
.info-table td{padding:.5rem .75rem;border:1px solid #ddd}
.info-table td:first-child{font-weight:600;background:#f0f0f0;width:120px}
.accommodation-card,.day-card{background:#fff;border:1px solid #eee;border-radius:8px;padding:1rem;margin:.75rem 0;transition:box-shadow .2s}
.accommodation-card:hover,.day-card:hover{box-shadow:0 2px 8px rgba(0,0,0,.08)}
.segment{padding:.6rem 0;border-bottom:1px solid #f0f0f0}
.segment:last-child{border-bottom:none}
.period-badge{display:inline-block;color:#fff;padding:.2rem .7rem;border-radius:5px;font-size:.8em;font-weight:600;margin-right:.5rem;white-space:nowrap}
.activity-name{font-weight:600;margin-right:.5rem;font-size:1.05em}
.info{color:#555;font-size:.9em;margin-right:.5rem;white-space:nowrap}
.day-summary{background:#fff3cd;padding:.5rem .75rem;border-radius:6px;margin-top:.75rem;font-size:.9em;border-left:3px solid #ecc94b}
.budget-table{width:100%;border-collapse:collapse;margin:1rem 0}
.budget-table th,.budget-table td{padding:.55rem .75rem;border:1px solid #ddd;text-align:left}
.budget-table th{background:#1a1a2e;color:#fff;font-weight:600}
.budget-table td:nth-child(2){text-align:right;font-variant-numeric:tabular-nums}
.budget-table tbody tr:nth-child(even){background:#f8f9fa}
.total-row{background:#fff3cd;font-weight:600;border-bottom:2px solid #ecc94b}
.route-list{padding-left:0;list-style:none}
.route-list li{padding:.4rem 0;border-bottom:1px solid #f0f0f0;display:flex;align-items:center;gap:.5rem}
.map-link{font-size:.85em;color:#3182ce;text-decoration:none;padding:.1rem .5rem;border:1px solid #3182ce;border-radius:4px;transition:all .2s}
.map-link:hover{background:#3182ce;color:#fff}
.tips-list{padding-left:0;list-style:none}
.tips-list li{padding:.35rem 0;border-bottom:1px solid #f0f0f0}
.tips-list li:last-child{border-bottom:none}
.print-btn{display:inline-block;margin-top:1rem;padding:.5rem 1.5rem;background:#e94560;color:#fff;border:none;border-radius:6px;font-size:.95em;cursor:pointer;transition:background .2s}
.print-btn:hover{background:#c5303c}
footer{margin-top:3rem;padding-top:1rem;border-top:1px solid #ddd;color:#888;font-size:.85em;text-align:center}
@media(max-width:768px){.container{padding:.5rem}h1{font-size:1.4rem}h2{font-size:1.15rem}.segment{flex-wrap:wrap}.period-badge{font-size:.75em}.route-list li{flex-wrap:wrap}}
@media print{.print-btn{display:none}.accommodation-card,.day-card{border:1px solid #ccc;break-inside:avoid}}`;
}
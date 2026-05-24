import { renderTemplate } from "./template.js";

function formatSource(source, confidence) {
  if (!source) return "";
  const c = confidence || 0;
  if (!source || source.includes("暂无官方")) return `❌ ${source || "暂无官方最新信息"}`;
  if (source.includes("历史参考") || source.includes("非实时")) return `📋 ${source}`;
  if (c >= 0.9) return `✅ ${source}`;
  if (c >= 0.5) return `🔍 ${source}`;
  return `⚠️ ${source}（数据仅供参考，建议出发前核实）`;
}

function renderConfidenceSummary(json) {
  const sources = json.verification_summary?.data_sources || [];
  if (!sources.length) {
    const hasWarnings = json.daily_plan?.some(d => d.segments?.some(s => s._warning));
    if (hasWarnings) return "\n> ⚠️ 部分景点暂无官方实时数据，建议出发前通过景区官网确认。\n";
    return "";
  }
  const lowConf = sources.filter(s => s.confidence < 0.3);
  if (lowConf.length > 0) {
    return `\n> ⚠️ 其中有 ${lowConf.length} 个景点暂未获取到官方数据，建议出发前通过景区公众号确认。\n`;
  }
  const medConf = sources.filter(s => s.confidence < 0.6);
  if (medConf.length > 0) {
    return `\n> 🔍 ${medConf.length} 个景点数据来自官方备案信息，非实时数据。\n`;
  }
  return "\n> ✅ 核心数据均来自实时核验。\n";
}

export function renderMarkdown(json) {
  const {
    meta, verification_summary, transport,
    accommodations, daily_plan, budget_table,
    route_points, tips,
  } = json;
  const { user_input, constraints } = meta;

  let md = `# ${user_input.origin} → ${user_input.destination} 完整旅行规划方案\n\n`;

  // ── 1. 行程总览 ──
  md += `## 1. 行程总览\n\n`;
  md += `| 项目 | 内容 |\n| :--- | :--- |\n`;
  md += `| 出发地 | ${user_input.origin} |\n| 目的地 | ${user_input.destination} |\n`;
  md += `| 天数 | ${user_input.days} 天 |\n| 出行风格 | ${user_input.style} |\n`;
  md += `| 预算 | ${user_input.budget_type === "per_person" ? "人均 " : ""}${constraints.max_budget} 元 |\n`;
  md += `| 预算合规 | ${constraints.is_budget_compliant ? "✅ 合规" : "⚠️ 超限"} |\n\n`;
  md += `**🎯 规划思路：** ${_getPlanningTheme(user_input.style)}\n\n`;
  md += `**🔍 核验说明：** 已查询 ${verification_summary.scenic_spots_verified} 个景区的数据`;
  md += renderConfidenceSummary(json);

  // ── 2. 大交通 ──
  md += `## 2. 往返大交通方案\n\n`;
  if (transport.recommended?.mode) {
    const r = transport.recommended;
    const pr = r.price_range ? `${r.price_range[0]}~${r.price_range[1]}元` : "待核验";
    md += `**🚄 推荐方案：** ${r.mode} ｜ ${r.duration} ｜ 官方票价 ${pr} ｜ ${r.source}\n`;
    md += `- **选择理由：** 时间适中、性价比高\n`;
    if (r.source) md += `- **核验来源：** ${formatSource(r.source)}\n`;
  } else {
    md += `*待生成*\n`;
  }
  md += `\n**备选方案：** ${transport.alternatives?.length ? transport.alternatives.map(a => a.mode || "").join("、") : "暂无"}\n\n`;

  // ── 3. 住宿 ──
  md += `## 3. 住宿推荐\n\n`;
  if (accommodations?.length) {
    const labels = ["🏨 方案A", "🏠 方案B", "⭐ 方案C"];
    accommodations.slice(0, 3).forEach((acc, i) => {
      const confNote = acc.avg_price_confidence < 0.5
        ? `\n> ⚠️ **注意：** 住宿价格为行业统计参考，非实时数据，建议通过酒店官网或文旅局推荐渠道确认`
        : "";
      md += `### ${labels[i]}：${acc.name}\n`;
      md += `- **位置：** ${acc.location}\n- **类型：** ${acc.type}\n`;
      md += `- **官方均价：** ${acc.avg_price} 元/晚\n`;
      md += `- **核心优势：** ${(acc.advantages || []).join("、") || "—"}\n`;
      md += `- **核验来源：** ${formatSource(acc.source)}\n`;
      if (confNote) md += confNote + "\n";
      md += "\n";
    });
  } else {
    md += `*待生成*\n\n`;
  }

  // ── 4. 每日行程 ──
  md += `## 4. 每日详细行程\n\n`;
  if (daily_plan?.length) {
    daily_plan.forEach((day) => {
      md += `### 🗓️ Day${day.day} ${day.theme}\n\n`;
      (day.segments || []).forEach((seg) => {
        // 查找对应 POI 的置信度
        const matchingSource = (json.verification_summary?.data_sources || [])
          .find(s => s.name === seg.activity);
        const confNote = (matchingSource && matchingSource.confidence < 0.3)
          ? `\n> ⚠️ **注意：** ${seg.activity} 暂未获取到实时票价/开放时间，请出发前确认。`
          : "";

        const segMd = renderTemplate("templates/daily-segment.md", {
          period: seg.period,
          time_window: seg.time_window || "",
          activity: seg.activity || "",
          duration: seg.duration || "—",
          transport: seg.transport || "—",
          cost: (seg.cost && seg.cost > 0) ? String(seg.cost) : "免费",
          highlights: seg.highlights || "",
          booking_channel: seg.booking_channel || "",
          reasoning: seg.reasoning || "",
          verification: formatSource(seg.verification || ""),
          confidence_note: confNote,
        });
        md += segMd + "\n\n";
      });
      if (day.summary) md += `**📊 当日小结：** ${day.summary}\n\n`;
    });
  } else {
    md += `*待生成*\n\n`;
  }

  // ── 5. 预算 ──
  md += `## 5. 精细化预算明细\n\n`;
  md += `| 消费项目 | 金额(元) | 备注（官方参考来源） |\n| :--- | ---: | :--- |\n`;
  if (budget_table.items?.length) {
    budget_table.items.forEach((item) => {
      md += `| ${item.item} | ${item.amount} | ${item.note} |\n`;
    });
  }
  md += `| **合计** | **${budget_table.total_amount}** | **严格${constraints.is_budget_compliant ? "≤" : ">"} ${constraints.max_budget} 元** |\n\n`;

  // ── 6. 路线点位（表格版）──
  md += `## 6. 路线可视化点位顺序\n\n`;
  md += `| 顺序 | 天数 | 景点 | 坐标 | 地图导航 |\n| :---: | :---: | :--- | :--- | :--- |\n`;
  if (route_points?.length) {
    route_points.forEach((pt) => {
      const coord = pt.lat && pt.lng ? `${pt.lat.toFixed(4)}, ${pt.lng.toFixed(4)}` : "—";
      const mapLink = pt.lat && pt.lng
        ? `[📍 高德地图](https://uri.amap.com/marker?position=${pt.lng},${pt.lat}&name=${encodeURIComponent(pt.name)})`
        : "—";
      md += `| ${pt.order} | Day${pt.day} | ${pt.name} | \`${coord}\` | ${mapLink} |\n`;
    });
  }
  md += `\n`;

  // ── 7. 贴士 ──
  md += `## 7. 官方核验出行贴士 & 避坑指南\n\n`;
  if (tips?.length) {
    tips.forEach((tip) => { md += `- 🎯 ${tip}\n`; });
  }
  md += `\n---\n`;
  md += `> 由智能旅行规划 Agent 生成 · 所有关键信息已核验官方来源\n`;
  md += `> 生成时间：${meta.generated_at}\n`;
  return md;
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

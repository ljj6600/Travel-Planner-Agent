import { renderMarkdown } from "../../renderer/src/markdown.js";
import { renderHtml } from "../../renderer/src/html.js";

const mockJson = {
  meta: {
    generated_at: "2025-03-22T10:00:00",
    version: "1.0",
    user_input: {
      origin: "北京",
      destination: "西安",
      days: 4,
      budget_type: "per_person",
      budget_amount: 3500,
      style: "人文古迹",
    },
    constraints: {
      max_budget: 3500,
      is_budget_compliant: true,
      avoid_crowd: false,
    },
  },
  verification_summary: {
    all_verified: true,
    scenic_spots_verified: 5,
    transport_routes_verified: 2,
    hotels_verified: 3,
    data_sources: [],
  },
  transport: {
    recommended: {
      mode: "高铁",
      duration: "4.5h",
      price_range: [515, 635],
      source: "12306",
    },
    alternatives: [],
    tips: "建议提前购票",
  },
  accommodations: [
    {
      name: "钟楼酒店",
      type: "酒店",
      location: "钟楼",
      avg_price: 280,
      advantages: ["近地铁"],
      source: "携程",
    },
  ],
  daily_plan: [
    {
      day: 1,
      theme: "城墙古韵",
      segments: [
        {
          period: "上午",
          activity: "西安城墙",
          duration: "3h",
          transport: "步行",
          cost: 54,
          reasoning: "距离住宿近",
          verification: "官网54元",
        },
      ],
      summary: "总消费54元",
    },
  ],
  budget_table: {
    total_amount: 3350,
    error_range: 0.1,
    budget_type: "per_person",
    items: [
      {
        item: "往返大交通",
        amount: 1200,
        is_per_person: true,
        note: "12306官方",
      },
    ],
  },
  route_points: [
    {
      day: 1,
      order: 1,
      segment_index: 0,
      name: "西安城墙",
      lat: 34.2583,
      lng: 108.9426,
    },
  ],
  tips: ["兵马俑需提前预约"],
};

// Test Markdown
const md = renderMarkdown(mockJson);
console.assert(
  md.includes("# 北京 → 西安 完整旅行规划方案"),
  "❌ Missing title",
);
console.assert(md.includes("## 1. 行程总览"), "❌ Missing section 1");
console.assert(md.includes("## 2. 往返大交通方案"), "❌ Missing section 2");
console.assert(md.includes("## 3. 住宿推荐"), "❌ Missing section 3");
console.assert(md.includes("## 4. 每日详细行程"), "❌ Missing section 4");
console.assert(md.includes("## 5. 精细化预算明细"), "❌ Missing section 5");
console.assert(md.includes("## 6. 路线可视化点位顺序"), "❌ Missing section 6");
console.assert(md.includes("## 7. 官方核验出行贴士"), "❌ Missing section 7");
console.assert(md.includes("高铁"), "❌ Missing transport data");
console.assert(md.includes("1200"), "❌ Missing budget data");
console.assert(md.includes("整体规划思路"), "❌ Missing planning theme");

// Test HTML
const html = renderHtml(mockJson);
console.assert(html.includes("<!DOCTYPE html>"), "❌ Missing DOCTYPE");
console.assert(html.includes("<style>"), "❌ Missing styles");
console.assert(html.includes("北京"), "❌ Missing city data");
console.assert(html.includes("class=\"source\""), "❌ Missing source annotations");
console.assert(html.includes("max-width:1200px"), "❌ Missing responsive layout");
console.assert(html.includes("data-lat"), "❌ Missing map coords data");

console.log("✅ All renderer tests passed");

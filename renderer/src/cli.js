#!/usr/bin/env node
import { createInterface } from "node:readline";
import { stdin, stdout } from "node:process";
import { renderMarkdown } from "./markdown.js";
import { renderHtml } from "./html.js";
import { ensureOutputDir, getOutputPath, writeOutput, getDefaultOutputDir } from "./output.js";

const QUIET_FLAG = "--quiet";

async function readStdin() {
  return new Promise((resolve, reject) => {
    const rl = createInterface({ input: stdin });
    let raw = "";
    rl.on("line", (line) => {
      raw += line;
    });
    rl.on("close", () => resolve(raw));
    rl.on("error", (err) => reject(err));
  });
}

function parseArgs(argv) {
  const args = {
    isQuiet: false,
    outputDir: getDefaultOutputDir(),
    outputFormats: ["md", "html"],
  };

  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === QUIET_FLAG) {
      args.isQuiet = true;
    } else if (argv[i] === "--output-dir" && i + 1 < argv.length) {
      args.outputDir = argv[++i];
    } else if (argv[i] === "--format" && i + 1 < argv.length) {
      const fmt = argv[++i];
      args.outputFormats = fmt === "all" ? ["md", "html"] : [fmt];
    }
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));

  // 流式读取 stdin
  let raw;
  try {
    raw = await readStdin();
  } catch (err) {
    console.error(`[Renderer Error] stdin 读取失败: ${err.message}`);
    process.exit(1);
  }

  if (!raw || !raw.trim()) {
    console.error("[Renderer Error] 未接收到输入数据");
    process.exit(1);
  }

  let json;
  try {
    json = JSON.parse(raw);
  } catch {
    console.error("[Renderer Error] JSON 解析失败: 无效的 JSON 格式");
    process.exit(1);
  }

  // 检查错误标记
  if (json.error) {
    console.error(`[Engine Error] ${json.code}: ${json.message}`);
    process.exit(1);
  }

  // 轻量字段校验
  const required = ["meta", "daily_plan", "budget_table"];
  for (const key of required) {
    if (!(key in json)) {
      console.error(`[Renderer Error] 缺少必需字段: ${key}`);
      process.exit(1);
    }
  }

  const { meta } = json;
  const { user_input } = meta;
  const { origin, destination, days } = user_input;

  ensureOutputDir(args.outputDir);

  const generatedFiles = [];

  if (args.outputFormats.includes("md")) {
    const mdContent = renderMarkdown(json);
    const mdPath = writeOutput(
      getOutputPath(origin, destination, days, "md", args.outputDir),
      mdContent,
    );
    generatedFiles.push(mdPath);
  }

  if (args.outputFormats.includes("html")) {
    const htmlContent = renderHtml(json);
    const htmlPath = writeOutput(
      getOutputPath(origin, destination, days, "html", args.outputDir),
      htmlContent,
    );
    generatedFiles.push(htmlPath);
  }

  if (!args.isQuiet) {
    console.log(`✅ 旅行规划已生成：`);
    generatedFiles.forEach((p) => console.log(`   📄 ${p}`));
  } else {
    generatedFiles.forEach((p) => console.log(p));
  }
}

main().catch((err) => {
  console.error(`[Renderer Error] ${err.message}`);
  process.exit(1);
});

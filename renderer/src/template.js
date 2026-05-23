import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = resolve(fileURLToPath(import.meta.url), "..");

/**
 * 简易模板引擎：将模板中的 {{key}} 替换为 data 中的值
 * 支持嵌套路径，如 {{user_input.origin}}
 */
export function renderTemplate(templatePath, data) {
  const fullPath = resolve(__dirname, "..", templatePath);
  let tmpl = readFileSync(fullPath, "utf-8");
  return tmpl.replace(/\{\{([\w.]+)\}\}/g, (_, path) => {
    const val = path.split(".").reduce((obj, k) => (obj && obj[k] !== undefined ? obj[k] : ""), data);
    return String(val);
  });
}

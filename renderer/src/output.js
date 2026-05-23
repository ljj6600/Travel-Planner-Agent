import { writeFileSync, mkdirSync, existsSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

// 默认输出目录：相对于脚本所在位置的 ../output
const __dirname = dirname(fileURLToPath(import.meta.url));
const DEFAULT_OUTPUT_DIR = resolve(__dirname, "..", "..", "output");

export function getDefaultOutputDir() {
  return DEFAULT_OUTPUT_DIR;
}

export function ensureOutputDir(dir) {
  const resolved = resolve(dir);
  if (!existsSync(resolved)) {
    mkdirSync(resolved, { recursive: true });
  }
}

export function getOutputPath(origin, destination, days, ext, outputDir) {
  const now = new Date();
  const ts = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}${String(now.getHours()).padStart(2, "0")}${String(now.getMinutes()).padStart(2, "0")}${String(now.getSeconds()).padStart(2, "0")}`;
  const filename = `${origin}-${destination}_${days}d_${ts}.${ext}`;
  return join(resolve(outputDir), filename);
}

export function writeOutput(path, content) {
  writeFileSync(path, content, "utf-8");
  return resolve(path);
}

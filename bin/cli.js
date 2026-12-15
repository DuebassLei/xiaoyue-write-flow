#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const PKG_ROOT = path.resolve(__dirname, "..");
const pkg = require(path.join(PKG_ROOT, "package.json"));
const HOME = os.homedir();

// 常用智能体的技能目录；agents 为通用目录，也是默认安装位置
const TARGETS = {
  agents: path.join(HOME, ".agents", "skills"),
  trae: path.join(HOME, ".trae-cn", "skills"),
  claude: path.join(HOME, ".claude", "skills"),
  codex: path.join(HOME, ".codex", "skills"),
  cursor: path.join(HOME, ".cursor", "skills")
};

// 安装时跳过的本地数据与站点目录，避免把用户文章和部署文件带进技能目录
const SKIP_TOP = new Set([
  ".git",
  ".github",
  "node_modules",
  "workspace",
  "output",
  "dist",
  "landing",
  "examples",
  ".screenshots",
  ".trae-html-share-packages",
  "__pycache__",
  ".venv",
  "venv"
]);

function usage() {
  const rows = Object.entries(TARGETS)
    .map(([key, dir]) => `  ${key.padEnd(7)}${dir}${key === "agents" ? "   通用（默认）" : ""}`)
    .join("\n");
  console.log(`xiaoyue-write-flow v${pkg.version}

用法:
  xiaoyue-write-flow install [--target <名称>] [--dir <目录>] [--dry-run]
  xiaoyue-write-flow doctor
  xiaoyue-write-flow help

安装目标:
${rows}

优先级: --dir > --target > AGENT_SKILLS_DIR > 默认 agents
--dry-run 只打印安装位置，不复制文件。`);
}

function parseArgs(argv) {
  const args = { cmd: argv[0] || "help", dir: "", target: "", dryRun: false };
  for (let i = 1; i < argv.length; i++) {
    const item = argv[i];
    if (item === "--dir") args.dir = argv[++i] || "";
    else if (item.startsWith("--dir=")) args.dir = item.slice(6);
    else if (item === "--target") args.target = argv[++i] || "";
    else if (item.startsWith("--target=")) args.target = item.slice(9);
    else if (item === "--dry-run") args.dryRun = true;
    else if (item === "-h" || item === "--help") args.cmd = "help";
  }
  return args;
}

function resolveBase(args) {
  if (args.dir) return path.resolve(args.dir);
  if (args.target) {
    const key = args.target.toLowerCase();
    if (!TARGETS[key]) {
      throw new Error(`未知 target: ${args.target}（可选: ${Object.keys(TARGETS).join(", ")}）`);
    }
    return TARGETS[key];
  }
  if (process.env.AGENT_SKILLS_DIR) return path.resolve(process.env.AGENT_SKILLS_DIR);
  return TARGETS.agents;
}

function install(args) {
  let base;
  try {
    base = resolveBase(args);
  } catch (err) {
    console.error(err.message);
    process.exitCode = 1;
    return;
  }

  const dest = path.join(base, "xiaoyue-write-flow");

  if (dest === PKG_ROOT || dest.startsWith(PKG_ROOT + path.sep)) {
    console.error("安装目录不能位于技能包内部，请换一个 --dir。");
    process.exitCode = 1;
    return;
  }

  if (args.dryRun) {
    console.log(`安装位置: ${dest}`);
    console.log(fs.existsSync(dest) ? "已存在，正式安装会覆盖同名文件（不删除其他文件）" : "目标不存在，正式安装会创建");
    return;
  }

  fs.mkdirSync(dest, { recursive: true });
  fs.cpSync(PKG_ROOT, dest, {
    recursive: true,
    filter(src) {
      const rel = path.relative(PKG_ROOT, src);
      if (!rel) return true;
      const parts = rel.split(path.sep);
      if (parts.includes("__pycache__") || rel.endsWith(".pyc")) return false;
      if (parts[0] === "site") {
        return rel === "site" || rel === path.join("site", "assets") ||
          rel === path.join("site", "assets", "markdown.js");
      }
      return !SKIP_TOP.has(parts[0]);
    }
  });

  console.log(`已安装到 ${dest}`);
  console.log("下一步：");
  console.log(`  pip install -r "${path.join(dest, "requirements.txt")}"`);
  console.log("  复制 config.example.json 为 config.json 并填写公众号凭证");
  console.log("技能入口为 SKILL.md，重启智能体后按触发词使用。");
}

function findPython() {
  // Linux/macOS 常见只有 python3；Windows 常见 python / py。逐个探测。
  const candidates = process.platform === "win32"
    ? ["python", "py", "python3"]
    : ["python3", "python"];
  for (const cmd of candidates) {
    const result = spawnSync(cmd, ["--version"], { encoding: "utf8" });
    if (!result.error && result.status === 0) {
      return { cmd, version: (result.stdout || result.stderr || "").trim() };
    }
  }
  return null;
}

function doctor() {
  const python = findPython();
  if (!python) {
    console.error("未找到 python/python3，请安装 Python 3.9+ 并加入 PATH。");
    process.exitCode = 1;
    return;
  }
  console.log(`${python.version}（${python.cmd}）`);

  const deps = spawnSync(
    python.cmd,
    ["-c", "import requests, PIL; print('requests', requests.__version__); print('Pillow', PIL.__version__)"],
    { encoding: "utf8" }
  );
  if (deps.status !== 0) {
    console.error("依赖缺失：请执行 pip install -r requirements.txt");
    process.exitCode = 1;
    return;
  }
  console.log(deps.stdout.trim());
  console.log("环境正常。");
}

const args = parseArgs(process.argv.slice(2));
if (args.cmd === "install") install(args);
else if (args.cmd === "doctor") doctor();
else usage();

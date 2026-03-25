#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";

const CNINFO_BASE = "https://www.cninfo.com.cn";
const STATIC_BASE = "https://static.cninfo.com.cn";
const DEFAULT_HEADERS = {
  "accept": "application/json, text/plain, */*",
  "accept-language": "zh-CN,zh;q=0.9",
  "origin": CNINFO_BASE,
  "referer": `${CNINFO_BASE}/new/commonUrl/pageOfSearch?url=disclosure/list/search`,
  "user-agent": "Mozilla/5.0 CodexSkill/1.0",
};

const STOCK_DATASETS = {
  szse: "szse_stock",
  hke: "hke_stock",
  third: "gfzr_stock",
  fund: "fund_stock",
  bond: "bond_stock",
};

const REPORT_PRESETS = {
  all: [],
  "annual-report": ["category_ndbg_szsh"],
  "semiannual-report": ["category_bndbg_szsh"],
  "q1-report": ["category_yjdbg_szsh"],
  "q3-report": ["category_sjdbg_szsh"],
  correction: ["category_bcgz_szsh"],
  "intermediary-report": ["category_zj_szsh"],
  ipo: ["category_sf_szsh"],
  "follow-on": ["category_zf_szsh"],
};

function parseArgs(argv) {
  const positional = [];
  const options = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith("--")) {
      positional.push(token);
      continue;
    }
    const key = token.slice(2);
    const next = argv[i + 1];
    if (!next || next.startsWith("--")) {
      options[key] = true;
      continue;
    }
    i += 1;
    if (options[key] === undefined) {
      options[key] = next;
    } else if (Array.isArray(options[key])) {
      options[key].push(next);
    } else {
      options[key] = [options[key], next];
    }
  }
  return { positional, options };
}

function listify(value) {
  if (value === undefined || value === null || value === false) return [];
  return Array.isArray(value) ? value : [value];
}

function stripHtml(value) {
  return String(value ?? "").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
}

function slugify(value) {
  return String(value ?? "")
    .replace(/[\\/:*?"<>|]+/g, "-")
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 120) || "file";
}

function normalizeDate(value) {
  if (!value) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    throw new Error(`Invalid date: ${value}`);
  }
  return date.toISOString().slice(0, 10);
}

async function ensureDir(dir) {
  await fs.mkdir(dir, { recursive: true });
}

async function writeJson(filePath, data) {
  await ensureDir(path.dirname(filePath));
  await fs.writeFile(filePath, `${JSON.stringify(data, null, 2)}\n`, "utf8");
}

async function writeJsonl(filePath, rows) {
  await ensureDir(path.dirname(filePath));
  const content = rows.map((row) => JSON.stringify(row)).join("\n");
  await fs.writeFile(filePath, `${content}${rows.length ? "\n" : ""}`, "utf8");
}

async function fetchJson(url, init = {}) {
  const response = await fetch(url, {
    ...init,
    headers: {
      ...DEFAULT_HEADERS,
      ...(init.headers ?? {}),
    },
  });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function fetchBuffer(url, init = {}) {
  const response = await fetch(url, {
    ...init,
    headers: {
      ...DEFAULT_HEADERS,
      ...(init.headers ?? {}),
    },
  });
  if (!response.ok) {
    throw new Error(`Download failed: ${response.status} ${response.statusText}`);
  }
  return Buffer.from(await response.arrayBuffer());
}

function uniqueBy(items, keyFn) {
  const seen = new Set();
  const output = [];
  for (const item of items) {
    const key = keyFn(item);
    if (seen.has(key)) continue;
    seen.add(key);
    output.push(item);
  }
  return output;
}

async function loadStockList(market) {
  const dataset = STOCK_DATASETS[market];
  if (!dataset) {
    throw new Error(`Unsupported market: ${market}`);
  }
  const payload = await fetchJson(`${CNINFO_BASE}/new/data/${dataset}.json`);
  return payload.stockList ?? [];
}

function matchTarget(target, stockList) {
  const needle = String(target).trim().toLowerCase();
  if (!needle) return [];
  const exactCode = stockList.filter((item) => item.code === needle);
  if (exactCode.length) return exactCode;
  const exactName = stockList.filter((item) => String(item.zwjc).toLowerCase() === needle);
  if (exactName.length) return exactName;
  return stockList.filter((item) => {
    const code = String(item.code).toLowerCase();
    const name = String(item.zwjc).toLowerCase();
    const pinyin = String(item.pinyin).toLowerCase();
    return code.includes(needle) || name.includes(needle) || pinyin.startsWith(needle);
  }).slice(0, 10);
}

function inferFamily(title) {
  if (/年度报告|年报/.test(title)) return "annual-report";
  if (/半年度报告|半年报|中报/.test(title)) return "semiannual-report";
  if (/第一季度报告|一季报/.test(title)) return "q1-report";
  if (/第三季度报告|三季报/.test(title)) return "q3-report";
  if (/招股说明书|招股书/.test(title)) return "ipo";
  if (/审计报告|中介报告/.test(title)) return "intermediary-report";
  if (/修订|修订版|更正|更正版|补充|更新后/.test(title)) return "correction";
  return "other";
}

function inferPeriod(title, announcementDate) {
  let match = title.match(/(20\d{2})年(?:年度报告|年报)/);
  if (match) return match[1];
  match = title.match(/(20\d{2})年(?:半年度报告|半年报|中报)/);
  if (match) return `${match[1]}-H1`;
  match = title.match(/(20\d{2})年(?:第一季度报告|一季报)/);
  if (match) return `${match[1]}-Q1`;
  match = title.match(/(20\d{2})年(?:第三季度报告|三季报)/);
  if (match) return `${match[1]}-Q3`;
  match = title.match(/(20\d{2})年/);
  if (match) return match[1];
  return announcementDate ? announcementDate.slice(0, 4) : "unknown-period";
}

function normalizeAnnouncement(item) {
  const title = stripHtml(item.announcementTitle ?? item.shortTitle);
  const announcementDate = item.announcementTime
    ? new Date(Number(item.announcementTime)).toISOString().slice(0, 10)
    : "";

  return {
    secCode: String(item.secCode ?? ""),
    secName: stripHtml(item.secName ?? item.tileSecName),
    orgId: String(item.orgId ?? ""),
    announcementId: String(item.announcementId ?? ""),
    announcementTitle: title,
    announcementTime: Number(item.announcementTime ?? 0),
    announcementDate,
    adjunctUrl: String(item.adjunctUrl ?? ""),
    adjunctType: String(item.adjunctType ?? "PDF"),
    staticUrl: item.adjunctUrl ? `${STATIC_BASE}/${String(item.adjunctUrl).replace(/^\/+/, "")}` : "",
    reportFamily: inferFamily(title),
    reportPeriod: inferPeriod(title, announcementDate),
  };
}

function recordFlags(record) {
  const title = record.announcementTitle;
  return {
    revised: /修订|修订版|更正|更正版|补充|更新后/.test(title),
    summary: /摘要|简版/.test(title),
    english: /英文|英文版/.test(title),
    full: /(年度报告|年报|半年度报告|半年报|中报|第一季度报告|一季报|第三季度报告|三季报|招股说明书|招股书|审计报告)/.test(title),
  };
}

function scoreRecord(record) {
  const flags = recordFlags(record);
  let score = 0;
  if (flags.full) score += 100;
  if (flags.revised) score += 40;
  if (!flags.revised && flags.full) score += 20;
  if (record.reportPeriod && record.reportPeriod !== "unknown-period") score += 20;
  if (flags.summary) score -= 60;
  if (flags.english) score -= 30;
  return { ...record, flags, score };
}

async function queryAnnouncements({ market, resolvedTargets, reportType, dateFrom, dateTo, keyword }) {
  const body = new URLSearchParams({
    pageNum: "1",
    pageSize: "30",
    column: market,
    tabName: "fulltext",
    plate: "",
    stock: resolvedTargets.map((item) => `${item.code},${item.orgId}`).join(";"),
    searchkey: keyword || "",
    secid: "",
    category: (REPORT_PRESETS[reportType] ?? []).join(";"),
    trade: "",
    seDate: `${dateFrom}~${dateTo}`,
    sortName: "time",
    sortType: "desc",
    isHLtitle: "true",
  });

  const payload = await fetchJson(`${CNINFO_BASE}/new/hisAnnouncement/query`, {
    method: "POST",
    body,
    headers: {
      "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
    },
  });

  return uniqueBy((payload.announcements ?? []).map(normalizeAnnouncement), (item) => item.announcementId || item.staticUrl);
}

function selectAnnouncements(records, downloadPolicy, revisionPolicy) {
  const groups = new Map();
  for (const record of records) {
    const key = `${record.secCode}::${record.reportFamily}::${record.reportPeriod}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(record);
  }

  const selected = [];
  const decisionLog = [];

  for (const [groupKey, groupRecords] of groups.entries()) {
    const ranked = groupRecords.map(scoreRecord).sort((a, b) => b.score - a.score || b.announcementTime - a.announcementTime);
    const winner = ranked[0];
    const runnerUp = ranked[1];
    const ambiguous = runnerUp && Math.abs(winner.score - runnerUp.score) <= 15;

    if (downloadPolicy === "all-matches") {
      for (const item of ranked) {
        selected.push({ ...item, decision: "kept" });
        decisionLog.push({ groupKey, announcementId: item.announcementId, decision: "kept", reason: "download-policy=all-matches" });
      }
      continue;
    }

    if (ambiguous && revisionPolicy === "keep-both-when-uncertain") {
      for (const item of ranked.slice(0, 2)) {
        selected.push({ ...item, decision: "manual-review" });
        decisionLog.push({ groupKey, announcementId: item.announcementId, decision: "manual-review", reason: "ambiguous top pair" });
      }
      continue;
    }

    selected.push({ ...winner, decision: "preferred" });
    decisionLog.push({
      groupKey,
      announcementId: winner.announcementId,
      decision: "preferred",
      reason: winner.flags.revised ? "preferred revised version" : "highest deterministic score",
    });

    if (downloadPolicy === "latest-and-revisions") {
      for (const item of ranked.slice(1).filter((entry) => entry.flags.revised)) {
        selected.push({ ...item, decision: "revision-kept" });
        decisionLog.push({ groupKey, announcementId: item.announcementId, decision: "revision-kept", reason: "latest-and-revisions policy" });
      }
    }

    for (const item of ranked.slice(1)) {
      decisionLog.push({ groupKey, announcementId: item.announcementId, decision: "skipped", reason: "not selected" });
    }
  }

  return {
    selected: uniqueBy(selected, (item) => item.announcementId || item.staticUrl),
    decisionLog,
  };
}

function fileNameFor(record) {
  const ext = String(record.adjunctType || "pdf").toLowerCase();
  return `${record.secCode}_${slugify(record.secName)}_${record.reportFamily}_${record.reportPeriod}_${record.announcementId}_${slugify(record.announcementTitle)}.${ext}`;
}

async function downloadAnnouncements(records, outputDir) {
  await ensureDir(outputDir);
  const files = [];
  let downloaded = 0;
  let skippedExisting = 0;
  let failed = 0;

  for (const record of records) {
    const destination = path.join(outputDir, fileNameFor(record));
    try {
      await fs.access(destination);
      skippedExisting += 1;
      files.push({ announcementId: record.announcementId, status: "skipped-existing", path: destination });
      continue;
    } catch {}

    try {
      const buffer = await fetchBuffer(record.staticUrl);
      await fs.writeFile(destination, buffer);
      const sha256 = crypto.createHash("sha256").update(buffer).digest("hex");
      downloaded += 1;
      files.push({ announcementId: record.announcementId, status: "downloaded", path: destination, sha256 });
    } catch (error) {
      failed += 1;
      files.push({ announcementId: record.announcementId, status: "failed", path: destination, error: error.message });
    }
  }

  return { downloaded, skippedExisting, failed, files };
}

async function runSync(options) {
  const market = options.market || "szse";
  const targets = listify(options.target);
  const reportType = options["report-type"] || "all";
  const dateFrom = normalizeDate(options["date-from"]);
  const dateTo = normalizeDate(options["date-to"]);
  const keyword = options.keyword || "";
  const downloadPolicy = options["download-policy"] || "latest-only";
  const revisionPolicy = options["revision-policy"] || "prefer-revised";
  const outputDir = path.resolve(options["output-dir"] || "downloads/cninfo");
  const workspace = path.resolve(options.workspace || "downloads/cninfo-run");

  if (!targets.length) {
    throw new Error("sync requires at least one --target");
  }
  if (!dateFrom || !dateTo) {
    throw new Error("sync requires --date-from and --date-to");
  }

  const stockList = await loadStockList(market);
  const resolvedTargets = uniqueBy(
    targets.flatMap((target) => matchTarget(target, stockList)),
    (item) => `${item.code}::${item.orgId}`,
  );
  const unresolvedTargets = targets.filter((target) => matchTarget(target, stockList).length === 0);

  const rawManifest = await queryAnnouncements({
    market,
    resolvedTargets,
    reportType,
    dateFrom,
    dateTo,
    keyword,
  });

  const { selected, decisionLog } = selectAnnouncements(rawManifest, downloadPolicy, revisionPolicy);
  const downloadSummary = await downloadAnnouncements(selected, outputDir);

  await ensureDir(workspace);
  await writeJson(path.join(workspace, "targets.json"), { market, requestedTargets: targets, resolvedTargets, unresolvedTargets });
  await writeJson(path.join(workspace, "raw-manifest.json"), { count: rawManifest.length, announcements: rawManifest });
  await writeJson(path.join(workspace, "selected-manifest.json"), { count: selected.length, announcements: selected });
  await writeJsonl(path.join(workspace, "decision-log.jsonl"), decisionLog);
  await writeJson(path.join(workspace, "summary.json"), {
    market,
    reportType,
    dateFrom,
    dateTo,
    requestedTargets: targets,
    resolvedTargets: resolvedTargets.length,
    unresolvedTargets,
    rawCount: rawManifest.length,
    selectedCount: selected.length,
    outputDir,
    ...downloadSummary,
  });

  console.log(path.join(workspace, "summary.json"));
}

async function main() {
  const { positional, options } = parseArgs(process.argv.slice(2));
  if (positional[0] !== "sync") {
    throw new Error("Supported command: sync");
  }
  await runSync(options);
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});

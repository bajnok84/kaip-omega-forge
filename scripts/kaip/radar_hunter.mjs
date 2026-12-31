#!/usr/bin/env node
/**
 * KAIP v5.4 — 0-tokenes Radar Vadasz (GitHub Search API + HN Firebase API + RSS).
 * Kemény korlatok: MAX_JELOLT_PER_FUTAS=10, HTTP_TIMEOUT_MP=4, KORAI_STOP_MP=45, GitHub API <= 1000/ora.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  STATUSZOK,
  sanitizeAsi06Text,
  sha256Hex,
  wrapUntrustedData,
} from "./dlp_and_policy_gate.mjs";
import { evaluateAsi04Gate, SUPPORTED_LOCKFILES } from "./asi04_license_gate.mjs";

export const MAX_JELOLT_PER_FUTAS = 10;
export const HTTP_TIMEOUT_MP = 4;
export const KORAI_STOP_MP = 45;
export const GITHUB_API_ORA_KERET = 1000;

const NINETY_DAYS_MS = 90 * 24 * 60 * 60 * 1000;

function appendGithubOutput(outputPath, keyValues) {
  if (!outputPath) return;
  const lines = Object.entries(keyValues).map(([k, v]) => `${k}=${String(v)}`);
  fs.appendFileSync(outputPath, `${lines.join("\n")}\n`, "utf8");
}

export function canonicalRepoId(input) {
  const raw = String(input ?? "").trim();
  const ghMatch = raw.match(/github\.com\/([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+)/i);
  if (ghMatch) {
    return `${ghMatch[1].toLowerCase()}/${ghMatch[2].replace(/\.git$/i, "").toLowerCase()}`;
  }
  const simpleMatch = raw.match(/^([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+)$/);
  if (simpleMatch) {
    return `${simpleMatch[1].toLowerCase()}/${simpleMatch[2].replace(/\.git$/i, "").toLowerCase()}`;
  }
  return "";
}

export function computeSourceSha256(forrasUrl, repoId, cim) {
  return sha256Hex(
    `${sanitizeAsi06Text(forrasUrl)}|${canonicalRepoId(repoId)}|${sanitizeAsi06Text(cim)}`
  );
}

export function isRejectedWithin90d(repoId, rejectedData, nowMs = Date.now()) {
  const cid = canonicalRepoId(repoId);
  if (!cid) return false;
  const elemek = Array.isArray(rejectedData?.elemek) ? rejectedData.elemek : [];
  for (const elem of elemek) {
    if (canonicalRepoId(elem?.canonical_repo_id) !== cid) continue;
    const rejectedAt = Date.parse(elem?.elutasitva_iso || "");
    const expiresAt = Date.parse(elem?.lejarat_iso || "");
    if (Number.isFinite(expiresAt) && nowMs < expiresAt) return true;
    if (Number.isFinite(rejectedAt) && nowMs - rejectedAt < NINETY_DAYS_MS) return true;
  }
  return false;
}

async function fetchWithBudget(url, { fetchImpl, headers = {}, timeoutMs = HTTP_TIMEOUT_MP * 1000 }) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetchImpl(url, {
      method: "GET",
      headers: {
        "User-Agent": "kaip-v5.4-radar-hunter",
        ...headers,
      },
      signal: controller.signal,
    });
    return res;
  } finally {
    clearTimeout(timer);
  }
}

export function parseRssItems(xmlText) {
  const items = [];
  const rawXml = String(xmlText ?? "");
  const itemMatches = rawXml.matchAll(/<item\b[^>]*>([\s\S]*?)<\/item>/gi);
  for (const m of itemMatches) {
    const block = m[1];
    const titleMatch = block.match(/<title\b[^>]*>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/title>/i);
    const linkMatch = block.match(/<link\b[^>]*>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/link>/i);
    const descMatch = block.match(
      /<description\b[^>]*>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/description>/i
    );
    const title = sanitizeAsi06Text(titleMatch?.[1] || "").trim();
    const link = sanitizeAsi06Text(linkMatch?.[1] || "").trim();
    const description = sanitizeAsi06Text(descMatch?.[1] || "").trim();
    if (title && link) {
      items.push({ title, link, description });
    }
  }
  return items;
}

async function fetchGithubLockfiles(repoId, { fetchImpl, githubHeaders, timeoutMs, apiTracker }) {
  const files = {};
  for (const lf of SUPPORTED_LOCKFILES) {
    if (apiTracker.count >= GITHUB_API_ORA_KERET) break;
    apiTracker.count += 1;
    try {
      const res = await fetchWithBudget(
        `https://api.github.com/repos/${repoId}/contents/${encodeURIComponent(lf)}`,
        { fetchImpl, headers: githubHeaders, timeoutMs }
      );
      if (res?.status === 200) {
        const json = await res.json();
        if (json?.content && json?.encoding === "base64") {
          files[lf] = Buffer.from(json.content, "base64").toString("utf8");
        }
      }
    } catch {
      continue;
    }
  }
  return files;
}

export async function collectRadarCandidates({
  fetchImpl = fetch,
  githubToken = "",
  rejectedData = { elemek: [] },
  existingRepoIds = new Set(),
  existingHashes = new Set(),
  startMs = Date.now(),
  nowFn = Date.now,
  rssFeeds = ["https://github.com/topics/ai-agents.atom"],
} = {}) {
  const timeoutMs = HTTP_TIMEOUT_MP * 1000;
  const apiTracker = { count: 0 };
  const githubHeaders = {
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
  };
  if (githubToken) {
    githubHeaders.Authorization = `Bearer ${githubToken}`;
  }

  const timeExceeded = () => (nowFn() - startMs) / 1000 >= KORAI_STOP_MP;
  const seenRepos = new Set([...existingRepoIds].map(canonicalRepoId).filter(Boolean));
  const seenHashes = new Set([...existingHashes].filter(Boolean));
  const rawPool = [];

  if (!timeExceeded() && apiTracker.count < GITHUB_API_ORA_KERET) {
    apiTracker.count += 1;
    try {
      const q = encodeURIComponent("ai agent mcp license:mit OR license:apache-2.0");
      const url = `https://api.github.com/search/repositories?q=${q}&sort=updated&order=desc&per_page=10`;
      const res = await fetchWithBudget(url, { fetchImpl, headers: githubHeaders, timeoutMs });
      if (res?.status === 200) {
        const data = await res.json();
        for (const item of Array.isArray(data?.items) ? data.items : []) {
          const cid = canonicalRepoId(item?.full_name || "");
          if (!cid) continue;
          rawPool.push({
            forras_tipus: "github_search",
            canonical_repo_id: cid,
            forras_url: sanitizeAsi06Text(item?.html_url || `https://github.com/${cid}`),
            cim: sanitizeAsi06Text(item?.full_name || cid),
            leiras: sanitizeAsi06Text(item?.description || ""),
            repo_licenc: sanitizeAsi06Text(item?.license?.spdx_id || ""),
          });
        }
      }
    } catch {
      // Fail-safe: ugrunk a kovetkezo forrasra
    }
  }

  if (!timeExceeded() && rawPool.length < MAX_JELOLT_PER_FUTAS * 2) {
    try {
      const res = await fetchWithBudget(
        "https://hacker-news.firebaseio.com/v0/topstories.json",
        { fetchImpl, timeoutMs }
      );
      if (res?.status === 200) {
        const ids = await res.json();
        const slice = Array.isArray(ids) ? ids.slice(0, 8) : [];
        for (const id of slice) {
          if (timeExceeded()) break;
          const itemRes = await fetchWithBudget(
            `https://hacker-news.firebaseio.com/v0/item/${encodeURIComponent(String(id))}.json`,
            { fetchImpl, timeoutMs }
          );
          if (itemRes?.status !== 200) continue;
          const story = await itemRes.json();
          const cid = canonicalRepoId(story?.url || "");
          if (!cid) continue;
          rawPool.push({
            forras_tipus: "hacker_news",
            canonical_repo_id: cid,
            forras_url: sanitizeAsi06Text(story?.url || ""),
            cim: sanitizeAsi06Text(story?.title || cid),
            leiras: sanitizeAsi06Text(story?.title || ""),
            repo_licenc: "",
          });
        }
      }
    } catch {
      // Fail-safe: ugrunk az RSS forrasra
    }
  }

  for (const feedUrl of rssFeeds) {
    if (timeExceeded()) break;
    try {
      const res = await fetchWithBudget(feedUrl, { fetchImpl, timeoutMs });
      if (res?.status !== 200) continue;
      const xml = await res.text();
      for (const item of parseRssItems(xml).slice(0, 5)) {
        const cid = canonicalRepoId(item.link);
        if (!cid) continue;
        rawPool.push({
          forras_tipus: "rss",
          canonical_repo_id: cid,
          forras_url: item.link,
          cim: item.title,
          leiras: item.description,
          repo_licenc: "",
        });
      }
    } catch {
      continue;
    }
  }

  const accepted = [];
  const rejectedCount = { osszes: 0, asi04: 0, duplikalt: 0, tiltolista_90d: 0 };

  for (const item of rawPool) {
    if (timeExceeded() || accepted.length >= MAX_JELOLT_PER_FUTAS) break;

    const cid = canonicalRepoId(item.canonical_repo_id);
    if (!cid) continue;

    if (isRejectedWithin90d(cid, rejectedData, nowFn())) {
      rejectedCount.osszes += 1;
      rejectedCount.tiltolista_90d += 1;
      continue;
    }

    const hash = computeSourceSha256(item.forras_url, cid, item.cim);
    if (seenRepos.has(cid) || seenHashes.has(hash)) {
      rejectedCount.osszes += 1;
      rejectedCount.duplikalt += 1;
      continue;
    }

    let repoLicense = item.repo_licenc;
    if (!repoLicense && apiTracker.count < GITHUB_API_ORA_KERET) {
      apiTracker.count += 1;
      try {
        const licRes = await fetchWithBudget(`https://api.github.com/repos/${cid}/license`, {
          fetchImpl,
          headers: githubHeaders,
          timeoutMs,
        });
        if (licRes?.status === 200) {
          const licJson = await licRes.json();
          repoLicense = sanitizeAsi06Text(licJson?.license?.spdx_id || "");
        }
      } catch {
        repoLicense = "";
      }
    }

    const lockfiles = await fetchGithubLockfiles(cid, {
      fetchImpl,
      githubHeaders,
      timeoutMs,
      apiTracker,
    });

    const asi04 = await evaluateAsi04Gate({
      repoId: cid,
      repoLicense,
      metadataText: `${item.cim}\n${item.leiras}`,
      files: lockfiles,
      fetchImpl,
      timeoutMs,
      githubToken,
    });

    if (asi04.statusz !== STATUSZOK.SIKERES) {
      rejectedCount.osszes += 1;
      rejectedCount.asi04 += 1;
      continue;
    }

    seenRepos.add(cid);
    seenHashes.add(hash);

    const wrapped = wrapUntrustedData({
      forras: item.forras_url,
      tartalom: `${item.cim}\n${item.leiras}`,
      gyujtve_iso: new Date(nowFn()).toISOString(),
    });

    accepted.push({
      verzio: "5.4.0",
      statusz: STATUSZOK.SIKERES,
      canonical_repo_id: cid,
      forras_tipus: item.forras_tipus,
      forras_sha256: hash,
      repo_licenc: repoLicense,
      asi04_ellenorzes: asi04,
      adat_boritek: wrapped,
    });
  }

  return {
    statusz: accepted.length > 0 ? STATUSZOK.SIKERES : STATUSZOK.NINCS_TALALAT,
    jeloltek: accepted,
    elutasitva: rejectedCount,
    github_api_hivasok: apiTracker.count,
  };
}

function loadJsonOrDefault(filePath, fallback) {
  try {
    if (!fs.existsSync(filePath)) return fallback;
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch {
    return fallback;
  }
}

async function runCli() {
  const repoRoot = process.cwd();
  const rawDir = path.join(repoRoot, "kaip", "radar_raw");
  const rejectedPath = path.join(repoRoot, "kaip", "rejected_90d.json");
  const queuePath = path.join(repoRoot, "kaip", "forge_queue.json");

  fs.mkdirSync(rawDir, { recursive: true });
  const rejectedData = loadJsonOrDefault(rejectedPath, { verzio: "5.4.0", elemek: [] });
  const queueData = loadJsonOrDefault(queuePath, { elemek: [] });

  const existingRepoIds = new Set();
  const existingHashes = new Set();

  for (const elem of Array.isArray(queueData?.elemek) ? queueData.elemek : []) {
    if (elem?.canonical_repo_id) existingRepoIds.add(elem.canonical_repo_id);
    if (elem?.forras_sha256) existingHashes.add(elem.forras_sha256);
  }
  for (const name of fs.readdirSync(rawDir)) {
    if (!name.endsWith(".json")) continue;
    const item = loadJsonOrDefault(path.join(rawDir, name), null);
    if (item?.canonical_repo_id) existingRepoIds.add(item.canonical_repo_id);
    if (item?.forras_sha256) existingHashes.add(item.forras_sha256);
  }

  const res = await collectRadarCandidates({
    fetchImpl: fetch,
    githubToken: process.env.GITHUB_TOKEN || "",
    rejectedData,
    existingRepoIds,
    existingHashes,
  });

  if (res.jeloltek.length === 0) {
    console.log("NINCS TALÁLAT: 0 átment jelölt (0 felesleges commit).");
    appendGithubOutput(process.env.GITHUB_OUTPUT, {
      has_candidates: "false",
      statusz: STATUSZOK.NINCS_TALALAT,
      count: "0",
    });
    return;
  }

  for (const jelolt of res.jeloltek) {
    const safeName = `${jelolt.canonical_repo_id.replace(/[^a-z0-9._-]+/gi, "__")}__${jelolt.forras_sha256.slice(0, 12)}.json`;
    fs.writeFileSync(path.join(rawDir, safeName), `${JSON.stringify(jelolt, null, 2)}\n`, "utf8");
  }

  console.log(`SIKERES: ${res.jeloltek.length} jelölt mentve a kaip/radar_raw/ mappába.`);
  appendGithubOutput(process.env.GITHUB_OUTPUT, {
    has_candidates: "true",
    statusz: STATUSZOK.SIKERES,
    count: String(res.jeloltek.length),
  });
}

const isMain =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));

if (isMain) {
  runCli().catch((err) => {
    console.error(`HIBA: ${String(err?.message || "RADAR_FUTASI_HIBA")}`);
    appendGithubOutput(process.env.GITHUB_OUTPUT, {
      has_candidates: "false",
      statusz: STATUSZOK.HIBA,
    });
    process.exit(1);
  });
}

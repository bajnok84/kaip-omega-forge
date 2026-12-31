#!/usr/bin/env node
/**
 * KAIP v5.4 — Kettos Fail-Closed KILL_SWITCH or.
 * Kizarolag a GitHub API contents/KILL_SWITCH.ON?ref=main vegpontjat es
 * a KAIP_KILL_SWITCH repovaltozot ellenorzi. Helyi checkoutbol soha nem olvas.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const KILL_SWITCH_UZENET =
  "BLOKKOLVA: KILL_SWITCH aktív vagy olvashatatlan (0 írás, 0 külső hívás)";
export const HUNTER_PAUSED_UZENET =
  "BLOKKOLVA: HUNTER_PAUSED.ON aktív vagy olvashatatlan (0 írás, 0 külső hívás)";

const REPO_NAME_RE = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;

function appendGithubOutput(outputPath, keyValues) {
  if (!outputPath) {
    return;
  }
  const lines = Object.entries(keyValues).map(([k, v]) => `${k}=${String(v)}`);
  fs.appendFileSync(outputPath, `${lines.join("\n")}\n`, "utf8");
}

export async function checkRepoFileAbsentOnMain({
  repo,
  filePath,
  token = "",
  fetchImpl = fetch,
  timeoutMs = 4000,
}) {
  if (!repo || !REPO_NAME_RE.test(String(repo))) {
    return {
      jelen_van: true,
      elerheto: false,
      http_kod: null,
      hiba: "ERVENYTELEN_VAGY_HIANYZO_REPO",
    };
  }
  const cleanPath = String(filePath || "").replace(/^\/+/, "");
  if (!cleanPath || cleanPath.includes("..")) {
    return {
      jelen_van: true,
      elerheto: false,
      http_kod: null,
      hiba: "ERVENYTELEN_UTVONAL",
    };
  }

  const encodedPath = cleanPath
    .split("/")
    .map((seg) => encodeURIComponent(seg))
    .join("/");
  const url = `https://api.github.com/repos/${repo}/contents/${encodedPath}?ref=main`;

  const headers = {
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "kaip-v5.4-kill-switch-guard",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetchImpl(url, {
      method: "GET",
      headers,
      signal: controller.signal,
    });
    const status = Number(response?.status);
    if (status === 404) {
      return { jelen_van: false, elerheto: true, http_kod: 404 };
    }
    if (status === 200) {
      return { jelen_van: true, elerheto: true, http_kod: 200 };
    }
    return {
      jelen_van: true,
      elerheto: false,
      http_kod: Number.isFinite(status) ? status : null,
      hiba: `VARATLAN_HTTP_${Number.isFinite(status) ? status : "ISMERETLEN"}`,
    };
  } catch (err) {
    const message = err && err.name === "AbortError" ? "HTTP_TIMEOUT" : "HALOZATI_HIBA";
    return {
      jelen_van: true,
      elerheto: false,
      http_kod: null,
      hiba: message,
    };
  } finally {
    clearTimeout(timer);
  }
}

export async function checkKillSwitch({
  repo,
  token = "",
  env = process.env,
  fetchImpl = fetch,
  timeoutMs = 4000,
  checkPaused = false,
}) {
  const varValue = String(env?.KAIP_KILL_SWITCH ?? "").trim().toUpperCase();
  if (varValue === "ON") {
    return {
      statusz: "BLOKKOLVA",
      blocked: true,
      ok: "KAIP_KILL_SWITCH_VAR_ON",
      uzenet: KILL_SWITCH_UZENET,
      http_kod: null,
    };
  }

  const ksCheck = await checkRepoFileAbsentOnMain({
    repo,
    filePath: "KILL_SWITCH.ON",
    token,
    fetchImpl,
    timeoutMs,
  });

  if (ksCheck.jelen_van || !ksCheck.elerheto || ksCheck.http_kod !== 404) {
    return {
      statusz: "BLOKKOLVA",
      blocked: true,
      ok: ksCheck.http_kod === 200 ? "KILL_SWITCH_ON_MAIN" : ksCheck.hiba || "KILL_SWITCH_OLVASHATATLAN",
      uzenet: KILL_SWITCH_UZENET,
      http_kod: ksCheck.http_kod,
    };
  }

  if (checkPaused) {
    const pausedCheck = await checkRepoFileAbsentOnMain({
      repo,
      filePath: "HUNTER_PAUSED.ON",
      token,
      fetchImpl,
      timeoutMs,
    });
    if (pausedCheck.jelen_van || !pausedCheck.elerheto || pausedCheck.http_kod !== 404) {
      return {
        statusz: "BLOKKOLVA",
        blocked: true,
        ok: "HUNTER_PAUSED_AKTIV_VAGY_OLVASHATATLAN",
        uzenet: HUNTER_PAUSED_UZENET,
        http_kod: pausedCheck.http_kod,
      };
    }
  }

  return {
    statusz: "SIKERES",
    blocked: false,
    ok: "ENGEDELYEZVE",
    uzenet: "SIKERES: KILL_SWITCH inaktív (ref=main HTTP 404, KAIP_KILL_SWITCH!=ON)",
    http_kod: 404,
  };
}

async function runCli() {
  const args = new Set(process.argv.slice(2));
  const hardExit = args.has("--hard-exit");
  const checkPaused = args.has("--check-paused");

  const repo = process.env.GITHUB_REPOSITORY || "";
  const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";

  const result = await checkKillSwitch({
    repo,
    token,
    env: process.env,
    fetchImpl: fetch,
    timeoutMs: 4000,
    checkPaused,
  });

  appendGithubOutput(process.env.GITHUB_OUTPUT, {
    blocked: result.blocked ? "true" : "false",
    statusz: result.statusz,
    ok: result.ok,
  });

  if (result.blocked) {
    console.error(result.uzenet);
    process.exit(hardExit ? 1 : 0);
  }

  console.log(result.uzenet);
  process.exit(0);
}

const isMain =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));

if (isMain) {
  runCli().catch((err) => {
    console.error(KILL_SWITCH_UZENET);
    console.error(String(err?.message || "ISMERETLEN_HIBA"));
    appendGithubOutput(process.env.GITHUB_OUTPUT, {
      blocked: "true",
      statusz: "BLOKKOLVA",
      ok: "VARATLAN_KIVETEL",
    });
    process.exit(process.argv.includes("--hard-exit") ? 1 : 0);
  });
}

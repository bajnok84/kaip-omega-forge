/**
 * KAIP v5.4 — Fail-Closed OWASP ASI04 tranzitiv licenc-kapu.
 * Zart engedelyezett SPDX-lista: MIT, Apache-2.0, CC0-1.0, BSD-2-Clause, BSD-3-Clause, ISC.
 * AGPL/GPL/Hunyuan3D/EU-blokk vagy hianyzo lockfile/feloldhatatlan fuggoseg = ELUTASÍTVA.
 */

import { STATUSZOK } from "./dlp_and_policy_gate.mjs";

export const ALLOWED_SPDX = Object.freeze(
  new Set([
    "MIT",
    "Apache-2.0",
    "CC0-1.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
  ])
);

export const SUPPORTED_LOCKFILES = Object.freeze([
  "package-lock.json",
  "requirements.txt",
  "pyproject.toml",
  "Cargo.lock",
  "go.mod",
]);

const FORBIDDEN_LICENSE_RE =
  /(?:AGPL|GPL|LGPL|SSPL|HUNYUAN3D|CC-BY-NC|EU[-_ ]?BLOCK|NON[-_ ]?COMMERCIAL|PROPRIETARY|NOASSERTION)/i;

function normalizeSpdxToken(token) {
  return String(token ?? "")
    .trim()
    .replace(/^\(+|\)+$/g, "")
    .trim();
}

export function isAllowedSpdx(expr) {
  const raw = String(expr ?? "").trim();
  if (!raw) {
    return false;
  }
  if (FORBIDDEN_LICENSE_RE.test(raw)) {
    return false;
  }

  const orParts = raw.split(/\s+OR\s+/i).map((p) => p.trim()).filter(Boolean);
  if (orParts.length === 0) {
    return false;
  }

  return orParts.some((orPart) => {
    const andParts = orPart.split(/\s+AND\s+/i).map(normalizeSpdxToken).filter(Boolean);
    if (andParts.length === 0) {
      return false;
    }
    return andParts.every((tok) => ALLOWED_SPDX.has(tok));
  });
}

function hasForbiddenMetadata(text) {
  return FORBIDDEN_LICENSE_RE.test(String(text ?? ""));
}

async function fetchJsonWithTimeout(url, { fetchImpl = fetch, timeoutMs = 4000, headers = {} } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetchImpl(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        "User-Agent": "kaip-v5.4-asi04-gate",
        ...headers,
      },
      signal: controller.signal,
    });
    if (!res || res.status < 200 || res.status >= 300) {
      return { ok: false, hiba: `HTTP_${res?.status ?? "ISMERETLEN"}` };
    }
    const data = await res.json();
    return { ok: true, data };
  } catch (err) {
    return { ok: false, hiba: err?.name === "AbortError" ? "HTTP_TIMEOUT" : "HALOZATI_HIBA" };
  } finally {
    clearTimeout(timer);
  }
}

function parsePackageLock(content) {
  const data = JSON.parse(content);
  const deps = [];
  if (data && typeof data.packages === "object" && data.packages !== null) {
    for (const [pkgPath, meta] of Object.entries(data.packages)) {
      if (!pkgPath) {
        continue;
      }
      const name = pkgPath.split("node_modules/").pop();
      if (!name) {
        continue;
      }
      deps.push({
        okoszisztema: "npm",
        nev: name,
        verzio: meta?.version || "",
        inline_licenc: typeof meta?.license === "string" ? meta.license : "",
      });
    }
  } else if (data && typeof data.dependencies === "object" && data.dependencies !== null) {
    const walk = (obj) => {
      for (const [name, meta] of Object.entries(obj)) {
        deps.push({
          okoszisztema: "npm",
          nev: name,
          verzio: meta?.version || "",
          inline_licenc: typeof meta?.license === "string" ? meta.license : "",
        });
        if (meta?.dependencies && typeof meta.dependencies === "object") {
          walk(meta.dependencies);
        }
      }
    };
    walk(data.dependencies);
  }
  return deps;
}

function parseRequirementsTxt(content) {
  const deps = [];
  const lines = String(content ?? "").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.split("#")[0].trim();
    if (!line || line.startsWith("-")) {
      continue;
    }
    const match = line.match(/^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?/);
    if (!match) {
      continue;
    }
    deps.push({
      okoszisztema: "pypi",
      nev: match[1],
      verzio: "",
      inline_licenc: "",
    });
  }
  return deps;
}

function parsePyprojectToml(content) {
  const deps = [];
  const depBlockMatch = String(content ?? "").match(/dependencies\s*=\s*\[([\s\S]*?)\]/);
  if (!depBlockMatch) {
    return deps;
  }
  const items = depBlockMatch[1].match(/["']([^"']+)["']/g) || [];
  for (const quoted of items) {
    const raw = quoted.slice(1, -1).trim();
    const match = raw.match(/^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?/);
    if (!match) {
      continue;
    }
    deps.push({
      okoszisztema: "pypi",
      nev: match[1],
      verzio: "",
      inline_licenc: "",
    });
  }
  return deps;
}

function parseCargoLock(content) {
  const deps = [];
  const blocks = String(content ?? "").split(/\[\[package\]\]/).slice(1);
  for (const block of blocks) {
    const nameMatch = block.match(/^\s*name\s*=\s*"([^"]+)"/m);
    if (!nameMatch) {
      continue;
    }
    const versionMatch = block.match(/^\s*version\s*=\s*"([^"]+)"/m);
    deps.push({
      okoszisztema: "crates",
      nev: nameMatch[1],
      verzio: versionMatch ? versionMatch[1] : "",
      inline_licenc: "",
    });
  }
  return deps;
}

function parseGoMod(content) {
  const deps = [];
  const text = String(content ?? "");
  const requireLines = [];
  const blockMatches = text.matchAll(/require\s*\(([\s\S]*?)\)/g);
  for (const bm of blockMatches) {
    requireLines.push(...bm[1].split(/\r?\n/));
  }
  const singleMatches = text.matchAll(/^require\s+([^\s(]+)\s+([^\s]+)/gm);
  for (const sm of singleMatches) {
    requireLines.push(`${sm[1]} ${sm[2]}`);
  }
  for (const rawLine of requireLines) {
    const line = rawLine.split("//")[0].trim();
    if (!line) {
      continue;
    }
    const parts = line.split(/\s+/);
    if (parts.length < 2) {
      continue;
    }
    deps.push({
      okoszisztema: "go",
      nev: parts[0],
      verzio: parts[1],
      inline_licenc: "",
    });
  }
  return deps;
}

function extractPypiLicense(info) {
  if (!info || typeof info !== "object") {
    return "";
  }
  if (typeof info.license_expression === "string" && info.license_expression.trim()) {
    return info.license_expression.trim();
  }
  if (typeof info.license === "string" && info.license.trim()) {
    return info.license.trim();
  }
  const classifiers = Array.isArray(info.classifiers) ? info.classifiers : [];
  for (const c of classifiers) {
    if (typeof c === "string" && c.startsWith("License :: OSI Approved :: ")) {
      const label = c.replace("License :: OSI Approved :: ", "").trim();
      if (label === "MIT License") return "MIT";
      if (label === "Apache Software License") return "Apache-2.0";
      if (label === "BSD License") return "BSD-3-Clause";
      if (label === "ISC License (ISCL)") return "ISC";
      return label;
    }
  }
  return "";
}

async function resolveDependencyLicense(dep, { fetchImpl, timeoutMs, githubToken }) {
  if (dep.inline_licenc) {
    return {
      ok: true,
      licenc: dep.inline_licenc,
      forras: "inline",
    };
  }

  if (dep.okoszisztema === "npm") {
    const encName = encodeURIComponent(dep.nev).replace(/%40/g, "@");
    const url = dep.verzio
      ? `https://registry.npmjs.org/${encName}/${encodeURIComponent(dep.verzio)}`
      : `https://registry.npmjs.org/${encName}/latest`;
    const res = await fetchJsonWithTimeout(url, { fetchImpl, timeoutMs });
    if (!res.ok) return { ok: false, hiba: res.hiba, forras: "npm" };
    const lic = typeof res.data?.license === "string" ? res.data.license : "";
    if (!lic) return { ok: false, hiba: "URES_SPDX", forras: "npm" };
    return { ok: true, licenc: lic, forras: "npm" };
  }

  if (dep.okoszisztema === "pypi") {
    const url = `https://pypi.org/pypi/${encodeURIComponent(dep.nev)}/json`;
    const res = await fetchJsonWithTimeout(url, { fetchImpl, timeoutMs });
    if (!res.ok) return { ok: false, hiba: res.hiba, forras: "pypi" };
    const lic = extractPypiLicense(res.data?.info);
    if (!lic) return { ok: false, hiba: "URES_SPDX", forras: "pypi" };
    return { ok: true, licenc: lic, forras: "pypi" };
  }

  if (dep.okoszisztema === "crates") {
    const url = `https://crates.io/api/v1/crates/${encodeURIComponent(dep.nev)}`;
    const res = await fetchJsonWithTimeout(url, { fetchImpl, timeoutMs });
    if (!res.ok) return { ok: false, hiba: res.hiba, forras: "crates" };
    const lic = String(res.data?.crate?.license || res.data?.versions?.[0]?.license || "").trim();
    if (!lic) return { ok: false, hiba: "URES_SPDX", forras: "crates" };
    return { ok: true, licenc: lic, forras: "crates" };
  }

  if (dep.okoszisztema === "go") {
    const ghMatch = dep.nev.match(/^github\.com\/([^/]+)\/([^/]+)/);
    if (!ghMatch) {
      return { ok: false, hiba: "NEM_FELOLDHATO_GO_MODUL", forras: "go" };
    }
    const headers = {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
    };
    if (githubToken) {
      headers.Authorization = `Bearer ${githubToken}`;
    }
    const url = `https://api.github.com/repos/${ghMatch[1]}/${ghMatch[2]}/license`;
    const res = await fetchJsonWithTimeout(url, { fetchImpl, timeoutMs, headers });
    if (!res.ok) return { ok: false, hiba: res.hiba, forras: "github" };
    const lic = String(res.data?.license?.spdx_id || "").trim();
    if (!lic) return { ok: false, hiba: "URES_SPDX", forras: "github" };
    return { ok: true, licenc: lic, forras: "github" };
  }

  return { ok: false, hiba: "ISMERETLEN_OKOSZISZTEMA", forras: "ismeretlen" };
}

export async function evaluateAsi04Gate({
  repoId = "",
  repoLicense = "",
  metadataText = "",
  files = {},
  fetchImpl = fetch,
  timeoutMs = 4000,
  githubToken = "",
  maxDeps = 200,
} = {}) {
  const combinedMeta = `${repoId}\n${repoLicense}\n${metadataText}`;
  if (hasForbiddenMetadata(combinedMeta)) {
    return {
      statusz: STATUSZOK.ELUTASITVA,
      ok: "TILTOTT_LICENC_VAGY_EU_BLOKK",
      ellenorzott_fuggosegek: 0,
      lockfileok: [],
    };
  }

  if (!isAllowedSpdx(repoLicense)) {
    return {
      statusz: STATUSZOK.ELUTASITVA,
      ok: "REPO_LICENC_NEM_ENGEDELYEZETT",
      ellenorzott_fuggosegek: 0,
      lockfileok: [],
    };
  }

  const presentLockfiles = SUPPORTED_LOCKFILES.filter(
    (name) => typeof files?.[name] === "string" && files[name].trim().length > 0
  );
  if (presentLockfiles.length === 0) {
    return {
      statusz: STATUSZOK.ELUTASITVA,
      ok: "HIANYZO_LOCKFILE",
      ellenorzott_fuggosegek: 0,
      lockfileok: [],
    };
  }

  const deps = [];
  try {
    for (const lf of presentLockfiles) {
      const content = files[lf];
      if (lf === "package-lock.json") deps.push(...parsePackageLock(content));
      else if (lf === "requirements.txt") deps.push(...parseRequirementsTxt(content));
      else if (lf === "pyproject.toml") deps.push(...parsePyprojectToml(content));
      else if (lf === "Cargo.lock") deps.push(...parseCargoLock(content));
      else if (lf === "go.mod") deps.push(...parseGoMod(content));
    }
  } catch {
    return {
      statusz: STATUSZOK.ELUTASITVA,
      ok: "SERULT_LOCKFILE",
      ellenorzott_fuggosegek: 0,
      lockfileok: presentLockfiles,
    };
  }

  if (deps.length > maxDeps) {
    return {
      statusz: STATUSZOK.ELUTASITVA,
      ok: "TUL_SOK_FUGGOSEG_FAIL_CLOSED",
      ellenorzott_fuggosegek: deps.length,
      lockfileok: presentLockfiles,
    };
  }

  const resolvedCache = new Map();
  let checkedCount = 0;

  for (const dep of deps) {
    if (hasForbiddenMetadata(dep.nev) || hasForbiddenMetadata(dep.inline_licenc)) {
      return {
        statusz: STATUSZOK.ELUTASITVA,
        ok: "TILTOTT_FUGGOSEG_LICENC",
        csomag: dep.nev,
        ellenorzott_fuggosegek: checkedCount,
        lockfileok: presentLockfiles,
      };
    }
    const cacheKey = `${dep.okoszisztema}:${dep.nev}:${dep.verzio}:${dep.inline_licenc}`;
    let licRes = resolvedCache.get(cacheKey);
    if (!licRes) {
      licRes = await resolveDependencyLicense(dep, { fetchImpl, timeoutMs, githubToken });
      resolvedCache.set(cacheKey, licRes);
    }
    if (!licRes.ok) {
      return {
        statusz: STATUSZOK.ELUTASITVA,
        ok: `FELOLDHATATLAN_FUGGOSEG_${licRes.hiba}`,
        csomag: dep.nev,
        ellenorzott_fuggosegek: checkedCount,
        lockfileok: presentLockfiles,
      };
    }
    if (!isAllowedSpdx(licRes.licenc)) {
      return {
        statusz: STATUSZOK.ELUTASITVA,
        ok: "TRANZITIV_LICENC_NEM_ENGEDELYEZETT",
        csomag: dep.nev,
        licenc: licRes.licenc,
        ellenorzott_fuggosegek: checkedCount,
        lockfileok: presentLockfiles,
      };
    }
    checkedCount += 1;
  }

  return {
    statusz: STATUSZOK.SIKERES,
    ok: "ASI04_RENDBEN",
    ellenorzott_fuggosegek: checkedCount,
    lockfileok: presentLockfiles,
  };
}

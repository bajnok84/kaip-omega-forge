/**
 * KAIP v5.4 — Determinisztikus 0-PII DLP, Policy-kapu, OWASP ASI06 tisztito,
 * Alkotmany-immutabilitasi vedelem es :free LLM Circuit Breaker kliens.
 */

import crypto from "node:crypto";

export const STATUSZOK = Object.freeze({
  SIKERES: "SIKERES",
  HIBA: "HIBA",
  NEM_IGAZOLT: "Nem igazolt",
  BIZONYTALAN: "bizonytalan",
  JOVAHAGYVA: "JÓVÁHAGYVA",
  VISSZADOBVA: "VISSZADOBVA",
  BLOKKOLVA: "BLOKKOLVA",
  NINCS_TALALAT: "NINCS TALÁLAT",
  ELUTASITVA: "ELUTASÍTVA",
});

export const SOR_ELETCKLUS = Object.freeze({
  VARAKOZIK_INDIT: "VÁRAKOZIK_INDÍT",
  ELFOGADVA: "ELFOGADVA",
  ELUTASITVA: "ELUTASÍTVA",
  LEJART: "LEJÁRT",
});

export const ALLOWED_URL_HOSTS = Object.freeze(
  new Set([
    "github.com",
    "api.github.com",
    "raw.githubusercontent.com",
    "news.ycombinator.com",
    "hacker-news.firebaseio.com",
    "registry.npmjs.org",
    "pypi.org",
    "crates.io",
    "openrouter.ai",
    "api.groq.com",
    "generativelanguage.googleapis.com",
    "spdx.org",
    "owasp.org",
    "nodejs.org",
    "docs.github.com",
  ])
);

export const FREE_MODEL_ALLOWLIST = Object.freeze([
  "meta-llama/llama-3.3-70b-instruct:free",
  "qwen/qwen3-coder:free",
  "deepseek/deepseek-r1:free",
  "mistralai/mistral-small-3.1-24b-instruct:free",
  "google/gemma-3-27b-it:free",
]);

export const CIRCUIT_BREAKER_MS = 60 * 60 * 1000;

const ASI06_INVISIBLE_TAGS_RE = /[\u{E0000}-\u{E007F}]/gu;

const DLP_PATTERNS = Object.freeze([
  {
    szabaly: "P0-1-EMAIL",
    re: /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g,
  },
  {
    szabaly: "P0-1-HU-TELEFON",
    re: /(?:\+36|0036|06)[\s.-]?(?:20|30|31|50|70|1|[2-9][0-9])[\s.-]?\d{3}[\s.-]?\d{3,4}\b/g,
  },
  {
    szabaly: "P0-1-VIN",
    re: /\b(?=[A-HJ-NPR-Z0-9]{17}\b)(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])(?=[A-HJ-NPR-Z0-9]*[0-9])[A-HJ-NPR-Z0-9]{11}[0-9]{6}\b/g,
  },
  {
    szabaly: "P0-1-GITHUB-PAT",
    re: /\bgithub_pat_[A-Za-z0-9_]{20,}\b/g,
  },
  {
    szabaly: "P0-1-GITHUB-TOKEN",
    re: /\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b/g,
  },
  {
    szabaly: "P0-1-GOOGLE-API-KEY",
    re: /\bAIza[0-9A-Za-z_-]{20,}\b/g,
  },
  {
    szabaly: "P0-1-SK-API-KEY",
    re: /\bsk-[A-Za-z0-9_-]{20,}\b/g,
  },
  {
    szabaly: "P0-1-AWS-KEY",
    re: /\bAKIA[0-9A-Z]{16}\b/g,
  },
  {
    szabaly: "P0-1-PRIVATE-KEY",
    re: /BEGIN (?:RSA|OPENSSH|EC|PGP|DSA) PRIVATE KEY/g,
  },
]);

const POLICY_FORBIDDEN_PATTERNS = Object.freeze([
  { szabaly: "POLICY-EVAL", re: /\beval\s*\(/gi },
  { szabaly: "POLICY-NEW-FUNCTION", re: /\bnew\s+Function\b/gi },
  { szabaly: "POLICY-CURL-PIPE-SH", re: /\bcurl\b[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:sh|bash|zsh)\b/gi },
  { szabaly: "POLICY-WGET-PIPE-SH", re: /\bwget\b[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:sh|bash|zsh)\b/gi },
  { szabaly: "POLICY-PRIVATE-SYNC", re: /\bprivate_sync\b/gi },
  { szabaly: "POLICY-PROPERTIES-SERVICE", re: /\bPropertiesService\b/g },
  { szabaly: "POLICY-DEPRECATED-GENAI-JS", re: /(?:google-gemini\/generative-ai-js|@google\/generative-ai\b)/gi },
  { szabaly: "POLICY-DEPRECATED-GEMMA-COOKBOOK", re: /google-gemini\/gemma-cookbook\b/gi },
  {
    szabaly: "POLICY-LOCAL-GEMINI-CLI",
    re: /(?:google-gemini\/gemini-cli|@google\/gemini-cli|\b(?:npm\s+install|npx|brew\s+install)\b[^\n]{0,80}\bgemini-cli\b)/gi,
  },
]);

const URL_RE = /https?:\/\/[^\s"'<>)\]]+/gi;

const CONSTITUTION_FORBIDDEN_REGEXES = Object.freeze([
  /(?:^|\/)agents\.md$/i,
  /(?:^|\/)kaip-kozpont(?:\/|$)/i,
  /(?:^|\/)kaip-valosag-pajzs(?:\/|$)/i,
  /(?:^|\/)p0(?:$|[-_./a-z0-9])/i,
  /(?:^|\/)\.github\/workflows\/kaip-forge-notary\.yml$/i,
  /(?:^|\/)scripts\/kaip\/forge_notary\.mjs$/i,
]);

const DELETE_OPS = new Set(["delete", "deleted", "rm", "unlink", "remove"]);

export function sanitizeAsi06Detailed(input) {
  const raw = String(input ?? "");
  let removed = 0;
  const cleaned = raw.replace(ASI06_INVISIBLE_TAGS_RE, () => {
    removed += 1;
    return "";
  });
  return { szoveg: cleaned, eltavolitott_db: removed };
}

export function sanitizeAsi06Text(input) {
  return sanitizeAsi06Detailed(input).szoveg;
}

export function sha256Hex(input) {
  return crypto.createHash("sha256").update(String(input ?? ""), "utf8").digest("hex");
}

export function wrapUntrustedData({ forras, tartalom, gyujtve_iso = new Date().toISOString() }) {
  const { szoveg, eltavolitott_db } = sanitizeAsi06Detailed(tartalom);
  const forrasTiszta = sanitizeAsi06Text(forras);
  return {
    besorolas: "UNTRUSTED_DATA",
    asi06_tisztitva: true,
    eltavolitott_karakterek: eltavolitott_db,
    forras: forrasTiszta,
    gyujtve_iso,
    forras_sha256: sha256Hex(`${forrasTiszta}\n${szoveg}`),
    tartalom: szoveg,
  };
}

export function scanDlp0Pii(input) {
  const text = String(input ?? "");
  const talalatok = [];
  for (const { szabaly, re } of DLP_PATTERNS) {
    re.lastIndex = 0;
    const matches = text.match(re);
    if (matches && matches.length > 0) {
      talalatok.push({ szabaly, db: matches.length });
    }
  }
  return {
    statusz: talalatok.length > 0 ? STATUSZOK.BLOKKOLVA : STATUSZOK.SIKERES,
    talalatok,
  };
}

function validateUrls(text, allowedHosts) {
  const talalatok = [];
  URL_RE.lastIndex = 0;
  const urls = text.match(URL_RE) || [];
  for (const rawUrl of urls) {
    const trimmed = rawUrl.replace(/[.,;:'")\]}>]+$/, "");
    let parsed;
    try {
      parsed = new URL(trimmed);
    } catch {
      talalatok.push({ szabaly: "POLICY-URL-ERVENYTELEN", host: "ismeretlen" });
      continue;
    }
    if (parsed.protocol !== "https:") {
      talalatok.push({ szabaly: "POLICY-URL-NEM-HTTPS", host: parsed.hostname.toLowerCase() });
      continue;
    }
    const host = parsed.hostname.toLowerCase();
    if (!allowedHosts.has(host)) {
      talalatok.push({ szabaly: "POLICY-URL-NEM-ENGEDELYEZETT", host });
    }
  }
  return talalatok;
}

export function evaluatePolicyGate(input, { allowedHosts = ALLOWED_URL_HOSTS } = {}) {
  const text = typeof input === "string" ? input : JSON.stringify(input ?? "");
  const dlp = scanDlp0Pii(text);
  const talalatok = [...dlp.talalatok];

  for (const { szabaly, re } of POLICY_FORBIDDEN_PATTERNS) {
    re.lastIndex = 0;
    const matches = text.match(re);
    if (matches && matches.length > 0) {
      talalatok.push({ szabaly, db: matches.length });
    }
  }

  const urlFindings = validateUrls(text, allowedHosts);
  for (const uf of urlFindings) {
    talalatok.push(uf);
  }

  return {
    statusz: talalatok.length > 0 ? STATUSZOK.BLOKKOLVA : STATUSZOK.SIKERES,
    talalatok,
  };
}

export function normalizeRepoPath(rawPath) {
  return String(rawPath ?? "")
    .trim()
    .replace(/\\/g, "/")
    .replace(/^\.\/+/, "")
    .replace(/^\/+/, "");
}

export function checkConstitutionPaths(paths = [], operations = []) {
  const tiltott = [];

  for (const op of operations) {
    const normOp = String(op ?? "").trim().toLowerCase();
    if (DELETE_OPS.has(normOp)) {
      tiltott.push({ tipus: "TORLES_TILTOTT", ertek: normOp });
    }
  }

  for (const rawPath of paths) {
    const norm = normalizeRepoPath(rawPath);
    if (!norm) {
      tiltott.push({ tipus: "URES_UTVONAL", ertek: "" });
      continue;
    }
    const segments = norm.split("/");
    if (segments.includes("..")) {
      tiltott.push({ tipus: "PATH_TRAVERSAL", ertek: norm });
      continue;
    }
    if (CONSTITUTION_FORBIDDEN_REGEXES.some((re) => re.test(norm))) {
      tiltott.push({ tipus: "ALKOTMANY_UTVONAL_TILTOTT", ertek: norm });
    }
  }

  return {
    statusz: tiltott.length > 0 ? STATUSZOK.BLOKKOLVA : STATUSZOK.SIKERES,
    tiltott_utvonalak: tiltott,
  };
}

export function parseRetryAfterMs(headerValue, nowMs = Date.now()) {
  if (!headerValue) {
    return CIRCUIT_BREAKER_MS;
  }
  const str = String(headerValue).trim();
  if (/^\d+$/.test(str)) {
    return Number(str) * 1000;
  }
  const parsedDate = Date.parse(str);
  if (Number.isFinite(parsedDate) && parsedDate > nowMs) {
    return parsedDate - nowMs;
  }
  return CIRCUIT_BREAKER_MS;
}

export function isAllowedFreeModel(model) {
  const m = String(model ?? "").trim();
  return m.endsWith(":free") && FREE_MODEL_ALLOWLIST.includes(m);
}

export function createFreeLlmClient({
  apiKey = "",
  endpoint = "https://openrouter.ai/api/v1/chat/completions",
  fetchImpl = fetch,
  timeoutMs = 15000,
  nowFn = Date.now,
} = {}) {
  let paidBlocked = false;
  let circuitOpenUntilMs = 0;

  let endpointHost = "";
  try {
    const ep = new URL(endpoint);
    if (ep.protocol === "https:") {
      endpointHost = ep.hostname.toLowerCase();
    }
  } catch {
    endpointHost = "";
  }

  return {
    getAllapot() {
      return {
        paidBlocked,
        circuitOpenUntilMs,
        circuitAktiv: nowFn() < circuitOpenUntilMs,
      };
    },
    async invoke({ model, messages, temperature = 0.1 }) {
      const now = nowFn();
      if (paidBlocked) {
        return {
          statusz: STATUSZOK.BLOKKOLVA,
          ok: "HTTP_402_FIZETOS_TILTAS",
          uzenet: "BLOKKOLVA: korabbi HTTP 402 fizetos valasz miatt veglegesen lezarva",
        };
      }
      if (!isAllowedFreeModel(model)) {
        return {
          statusz: STATUSZOK.BLOKKOLVA,
          ok: "MODELL_NEM_ENGEDELYEZETT",
          uzenet: "BLOKKOLVA: csak a zart :free allowlist modelljei engedelyezettek",
        };
      }
      if (!ALLOWED_URL_HOSTS.has(endpointHost)) {
        return {
          statusz: STATUSZOK.BLOKKOLVA,
          ok: "ENDPOINT_NEM_ENGEDELYEZETT",
          uzenet: "BLOKKOLVA: LLM vegpont nincs a HTTPS allowlistan",
        };
      }
      if (now < circuitOpenUntilMs) {
        return {
          statusz: STATUSZOK.BLOKKOLVA,
          ok: "CIRCUIT_BREAKER_NYITVA",
          ujraproba_eztol_ms: circuitOpenUntilMs,
          uzenet: "BLOKKOLVA: 60 perces Circuit Breaker aktiv",
        };
      }
      if (!apiKey) {
        return {
          statusz: STATUSZOK.NINCS_TALALAT,
          ok: "NINCS_FREE_API_KULCS",
          uzenet: "NINCS TALÁLAT: nincs konfigurált :free API-kulcs",
        };
      }

      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetchImpl(endpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${apiKey}`,
            "User-Agent": "kaip-v5.4-forge-pipeline",
          },
          body: JSON.stringify({ model, messages, temperature }),
          signal: controller.signal,
        });

        const status = Number(res?.status);
        if (status === 402) {
          paidBlocked = true;
          circuitOpenUntilMs = Number.MAX_SAFE_INTEGER;
          return {
            statusz: STATUSZOK.BLOKKOLVA,
            ok: "HTTP_402_FIZETOS_TILTAS",
            http_kod: 402,
            uzenet: "BLOKKOLVA: HTTP 402 fizetes szukseges — azonnali vegleges tiltas",
          };
        }
        if (status === 429 || status >= 500) {
          const retryAfterHeader =
            typeof res?.headers?.get === "function"
              ? res.headers.get("retry-after")
              : null;
          const waitMs = Math.max(
            parseRetryAfterMs(retryAfterHeader, nowFn()),
            CIRCUIT_BREAKER_MS
          );
          circuitOpenUntilMs = nowFn() + waitMs;
          return {
            statusz: STATUSZOK.BLOKKOLVA,
            ok: status === 429 ? "HTTP_429_CIRCUIT_BREAKER" : `HTTP_${status}_CIRCUIT_BREAKER`,
            http_kod: status,
            ujraproba_eztol_ms: circuitOpenUntilMs,
            uzenet: "BLOKKOLVA: kvota vagy szerverhiba miatt 60 perces Circuit Breaker aktiv",
          };
        }
        if (status < 200 || status >= 300) {
          return {
            statusz: STATUSZOK.HIBA,
            ok: `HTTP_${status}`,
            http_kod: status,
            uzenet: `HIBA: varatlan LLM HTTP valasz (${status})`,
          };
        }

        const data = await res.json();
        const content = data?.choices?.[0]?.message?.content ?? "";
        return {
          statusz: STATUSZOK.SIKERES,
          modell: model,
          tartalom: sanitizeAsi06Text(content),
        };
      } catch (err) {
        circuitOpenUntilMs = nowFn() + CIRCUIT_BREAKER_MS;
        return {
          statusz: STATUSZOK.HIBA,
          ok: err?.name === "AbortError" ? "HTTP_TIMEOUT" : "HALOZATI_HIBA",
          ujraproba_eztol_ms: circuitOpenUntilMs,
          uzenet: "HIBA: LLM hivas sikertelen, Circuit Breaker nyitva",
        };
      } finally {
        clearTimeout(timer);
      }
    },
  };
}

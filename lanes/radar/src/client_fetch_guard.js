"use strict";

const DEFAULT_TIMEOUT_MS = 8000;

async function fetchWithTimeout(url, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  if (timeoutMs <= 0 || timeoutMs > 10000) {
    throw new RangeError("Timeout must be between 1ms and 10000ms");
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new Error("FETCH_TIMEOUT_8000MS")), timeoutMs);
  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal
    });
    if (response.status === 402) {
      throw new Error("PAID_API_BLOCKED_402");
    }
    return response;
  } finally {
    clearTimeout(timer);
  }
}

async function fetchWithCloudflareFailover(primaryUrl, options = {}, env = process.env) {
  const gatewayUrl = (env.CF_AI_GATEWAY_URL || "").trim();
  const gatewayToken = (env.CF_AI_GATEWAY_TOKEN || "").trim();
  const candidates = [{ name: "primary", url: primaryUrl, headers: options.headers || {} }];

  if (gatewayUrl) {
    const gwHeaders = { ...(options.headers || {}) };
    if (gatewayToken) {
      gwHeaders.Authorization = `Bearer ${gatewayToken}`;
    }
    candidates.push({
      name: "cloudflare_ai_gateway",
      url: gatewayUrl,
      headers: gwHeaders
    });
  }

  let lastError = null;
  for (const candidate of candidates) {
    try {
      const res = await fetchWithTimeout(
        candidate.url,
        { ...options, headers: candidate.headers },
        DEFAULT_TIMEOUT_MS
      );
      if (res.status === 429) {
        lastError = new Error(`HTTP_429_QUOTA_EXHAUSTED:${candidate.name}`);
        continue;
      }
      if (!res.ok) {
        lastError = new Error(`HTTP_${res.status}:${candidate.name}`);
        continue;
      }
      return { provider: candidate.name, response: res };
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError || new Error("ALL_PROVIDERS_FAILED");
}

module.exports = {
  DEFAULT_TIMEOUT_MS,
  fetchWithTimeout,
  fetchWithCloudflareFailover
};

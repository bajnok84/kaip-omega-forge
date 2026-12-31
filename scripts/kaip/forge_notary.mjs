#!/usr/bin/env node
/**
 * KAIP v5.4 — Forge Notary (2. Policy-kapu + Alkotmany-immutabilitas + SHA-egyezes + PR/tiltolista).
 * Soha nem pushol kozvetlenul a main agra.
 */

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  SOR_ELETCKLUS,
  STATUSZOK,
  checkConstitutionPaths,
  evaluatePolicyGate,
  sanitizeAsi06Text,
} from "./dlp_and_policy_gate.mjs";
import { computePayloadSha256 } from "./forge_pipeline.mjs";

const NINETY_DAYS_MS = 90 * 24 * 60 * 60 * 1000;
const HEX64_RE = /^[0-9a-f]{64}$/i;

function timingSafeHexEqual(a, b) {
  if (!HEX64_RE.test(String(a || "")) || !HEX64_RE.test(String(b || ""))) {
    return false;
  }
  const bufA = Buffer.from(String(a).toLowerCase(), "hex");
  const bufB = Buffer.from(String(b).toLowerCase(), "hex");
  if (bufA.length !== bufB.length) {
    return false;
  }
  return crypto.timingSafeEqual(bufA, bufB);
}

function buildCompactLearningEntry(elem, nowDate) {
  const raw = sanitizeAsi06Text(elem?.payload?.tanulsag_1_3_sor || "").trim();
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
    .slice(0, 3);
  if (lines.length === 0) {
    return `- [${elem.id}] (${nowDate.toISOString().slice(0, 10)}) Jóváhagyott modul: ${elem.canonical_repo_id} (P0-4 szűrt tény).`;
  }
  return lines
    .map((l, idx) => (idx === 0 ? `- [${elem.id}] (${nowDate.toISOString().slice(0, 10)}) ${l}` : `  ${l}`))
    .join("\n");
}

function buildRuleTestRow(elem) {
  const safeId = `RT-V54-N-${String(elem.id || "ELEM").replace(/[^A-Za-z0-9_-]/g, "").slice(-12)}`;
  const desc = sanitizeAsi06Text(elem?.payload?.rule_test_javaslat || `Notary elfogadott elem ${elem.id}`)
    .replace(/[\t\r\n]+/g, " ")
    .slice(0, 160);
  return `${safeId}\tP0-5\tnotary\tnotary_entry_check\tkaip/forge_queue.json\tSIKERES\t${desc}`;
}

export function processNotaryDecision({
  forgeId,
  payloadSha256,
  dontes,
  queueData,
  rejectedData,
  operations = [],
  nowDate = new Date(),
}) {
  const cleanId = String(forgeId || "").trim();
  const cleanDecision = String(dontes || "").trim().toUpperCase();
  if (cleanDecision !== SOR_ELETCKLUS.ELFOGADVA && cleanDecision !== SOR_ELETCKLUS.ELUTASITVA) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "ERVENYTELEN_DONTES",
      uzenet: "BLOKKOLVA: a dontes csak ELFOGADVA vagy ELUTASÍTVA lehet",
    };
  }

  const queue = structuredClone(queueData || {});
  const rejected = structuredClone(rejectedData || { verzio: "5.4.0", elemek: [] });
  queue.elemek = Array.isArray(queue.elemek) ? queue.elemek : [];
  rejected.elemek = Array.isArray(rejected.elemek) ? rejected.elemek : [];

  const elem = queue.elemek.find((e) => e?.id === cleanId);
  if (!elem) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "FORGE_ID_NEM_TALALHATO",
      uzenet: `BLOKKOLVA: ${cleanId} nem talalhato a forge_queue.json fajlban`,
    };
  }

  const recomputedSha = computePayloadSha256(elem.payload || {});
  if (
    !timingSafeHexEqual(elem.payload_sha256, payloadSha256) ||
    !timingSafeHexEqual(recomputedSha, payloadSha256)
  ) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "PAYLOAD_SHA256_ELTERES",
      uzenet: "BLOKKOLVA: az id + payload_sha256 ellenorzes elbukott",
    };
  }

  const policy2 = evaluatePolicyGate(elem.payload || {});
  if (policy2.statusz !== STATUSZOK.SIKERES) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "POLICY_KAPU_2_BLOKKOLVA",
      talalatok: policy2.talalatok,
      uzenet: "BLOKKOLVA: a 2. determinisztikus Policy-kapu elutasitotta a csomagot",
    };
  }

  const paths = Array.isArray(elem?.payload?.erintett_utvonalak)
    ? elem.payload.erintett_utvonalak
    : [];
  const constCheck = checkConstitutionPaths(paths, operations);
  if (constCheck.statusz !== STATUSZOK.SIKERES) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "ALKOTMANY_UTVONAL_TILTOTT",
      tiltott_utvonalak: constCheck.tiltott_utvonalak,
      uzenet: "BLOKKOLVA: Alkotmany-immutabilitasi utvonal-tiltas vagy torles serult",
    };
  }

  queue.rev = (Number.isInteger(queue.rev) ? queue.rev : 1) + 1;

  if (cleanDecision === SOR_ELETCKLUS.ELFOGADVA) {
    elem.statusz = SOR_ELETCKLUS.ELFOGADVA;
    elem.dontes_iso = nowDate.toISOString();
    queue.egymast_koveto_elutasitas = 0;

    return {
      statusz: STATUSZOK.SIKERES,
      dontes: SOR_ELETCKLUS.ELFOGADVA,
      queueData: queue,
      rejectedData: rejected,
      learningEntry: buildCompactLearningEntry(elem, nowDate),
      ruleTestRow: buildRuleTestRow(elem),
      createHunterPaused: false,
    };
  }

  elem.statusz = SOR_ELETCKLUS.ELUTASITVA;
  elem.dontes_iso = nowDate.toISOString();
  const nextCount = (Number.isInteger(queue.egymast_koveto_elutasitas)
    ? queue.egymast_koveto_elutasitas
    : 0) + 1;
  queue.egymast_koveto_elutasitas = nextCount;

  const expiresIso = new Date(nowDate.getTime() + NINETY_DAYS_MS).toISOString();
  rejected.elemek.push({
    canonical_repo_id: elem.canonical_repo_id,
    forge_id: elem.id,
    elutasitva_iso: nowDate.toISOString(),
    lejarat_iso: expiresIso,
  });

  return {
    statusz: STATUSZOK.SIKERES,
    dontes: SOR_ELETCKLUS.ELUTASITVA,
    queueData: queue,
    rejectedData: rejected,
    learningEntry: null,
    ruleTestRow: null,
    createHunterPaused: nextCount >= 3,
    egymast_koveto_elutasitas: nextCount,
  };
}

async function githubApiRequest(url, { token, method = "GET", body = null, fetchImpl = fetch }) {
  const res = await fetchImpl(url, {
    method,
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      "User-Agent": "kaip-v5.4-forge-notary",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    throw new Error(`GITHUB_API_HTTP_${res.status}`);
  }
  return res.json();
}

async function openNotaryBranchPr({ repo, token, branchName, title, body, filesToWrite, fetchImpl = fetch }) {
  const baseUrl = `https://api.github.com/repos/${repo}`;
  const mainRef = await githubApiRequest(`${baseUrl}/git/ref/heads/main`, { token, fetchImpl });
  const baseCommitSha = mainRef.object.sha;
  const baseCommit = await githubApiRequest(`${baseUrl}/git/commits/${baseCommitSha}`, {
    token,
    fetchImpl,
  });

  const treeEntries = [];
  for (const [filePath, content] of Object.entries(filesToWrite)) {
    const blob = await githubApiRequest(`${baseUrl}/git/blobs`, {
      token,
      method: "POST",
      body: { content, encoding: "utf-8" },
      fetchImpl,
    });
    treeEntries.push({
      path: filePath,
      mode: "100644",
      type: "blob",
      sha: blob.sha,
    });
  }

  const newTree = await githubApiRequest(`${baseUrl}/git/trees`, {
    token,
    method: "POST",
    body: { base_tree: baseCommit.tree.sha, tree: treeEntries },
    fetchImpl,
  });

  const newCommit = await githubApiRequest(`${baseUrl}/git/commits`, {
    token,
    method: "POST",
    body: {
      message: title,
      tree: newTree.sha,
      parents: [baseCommitSha],
    },
    fetchImpl,
  });

  await githubApiRequest(`${baseUrl}/git/refs`, {
    token,
    method: "POST",
    body: { ref: `refs/heads/${branchName}`, sha: newCommit.sha },
    fetchImpl,
  });

  const pr = await githubApiRequest(`${baseUrl}/pulls`, {
    token,
    method: "POST",
    body: { title, head: branchName, base: "main", body },
    fetchImpl,
  });

  return pr.html_url;
}

async function runCli() {
  const repoRoot = process.cwd();
  const queuePath = path.join(repoRoot, "kaip", "forge_queue.json");
  const rejectedPath = path.join(repoRoot, "kaip", "rejected_90d.json");
  const learningsPath = path.join(repoRoot, "kaip", "learnings.md");
  const ruleTestsPath = path.join(repoRoot, "rule-tests.tsv");

  const forgeId = process.env.FORGE_ID || "";
  const payloadSha256 = process.env.PAYLOAD_SHA256 || "";
  const dontes = process.env.DONTES || "";

  const queueData = JSON.parse(fs.readFileSync(queuePath, "utf8"));
  const rejectedData = JSON.parse(fs.readFileSync(rejectedPath, "utf8"));

  const outcome = processNotaryDecision({
    forgeId,
    payloadSha256,
    dontes,
    queueData,
    rejectedData,
  });

  if (outcome.statusz !== STATUSZOK.SIKERES) {
    console.error(outcome.uzenet || "BLOKKOLVA: Notary ellenorzes sikertelen.");
    process.exit(1);
  }

  const filesToWrite = {
    "kaip/forge_queue.json": `${JSON.stringify(outcome.queueData, null, 2)}\n`,
    "kaip/rejected_90d.json": `${JSON.stringify(outcome.rejectedData, null, 2)}\n`,
  };

  if (outcome.dontes === SOR_ELETCKLUS.ELFOGADVA) {
    const oldLearnings = fs.readFileSync(learningsPath, "utf8");
    const oldTests = fs.readFileSync(ruleTestsPath, "utf8").trimEnd();
    filesToWrite["kaip/learnings.md"] = `${oldLearnings.trimEnd()}\n${outcome.learningEntry}\n`;
    filesToWrite["rule-tests.tsv"] = `${oldTests}\n${outcome.ruleTestRow}\n`;
  } else if (outcome.createHunterPaused) {
    filesToWrite["HUNTER_PAUSED.ON"] =
      `PAUSED: 3 egymást követő emberi ELUTASÍTVA döntés (${new Date().toISOString()}).\n`;
  }

  const notaryToken = process.env.KAIP_NOTARY_TOKEN || "";
  const fallbackToken = process.env.GITHUB_TOKEN || "";
  const effectiveToken = notaryToken || fallbackToken;
  const repo = process.env.GITHUB_REPOSITORY || "";

  if (!notaryToken && fallbackToken) {
    console.warn("FIGYELMEZTETÉS: KAIP_NOTARY_TOKEN nincs beállítva, GITHUB_TOKEN tartalék fut.");
  }

  if (!effectiveToken || !repo) {
    console.log("SIKERES (SZÁRAZ PRÓBA): Notary ellenőrzés átment, nincs GitHub token a PR-nyitáshoz.");
    return;
  }

  const safeSlug = String(forgeId).toLowerCase().replace(/[^a-z0-9-]+/g, "-").slice(0, 32);
  const branchName = `kaip/notary-${safeSlug}-${Date.now().toString(36)}`;
  const prTitle =
    outcome.dontes === SOR_ELETCKLUS.ELFOGADVA
      ? `chore(kaip-notary): ELFOGADVA ${forgeId}`
      : `chore(kaip-notary): ELUTASÍTVA ${forgeId}`;
  const prBody =
    outcome.dontes === SOR_ELETCKLUS.ELFOGADVA
      ? `Notary által ellenőrzött \`ELFOGADVA\` döntés (${forgeId}).\n- payload_sha256: \`${payloadSha256}\`\n- 2. Policy-kapu + Alkotmány-védelem: \`SIKERES\``
      : `Notary által rögzített \`ELUTASÍTVA\` döntés (${forgeId}).\n- 90 napos tiltólista frissítve.\n- Egymást követő elutasítás: ${outcome.egymast_koveto_elutasitas}${outcome.createHunterPaused ? "\n- **HUNTER_PAUSED.ON létrehozva!**" : ""}`;

  const prUrl = await openNotaryBranchPr({
    repo,
    token: effectiveToken,
    branchName,
    title: prTitle,
    body: prBody,
    filesToWrite,
  });

  console.log(`SIKERES: Notary PR megnyitva: ${prUrl}`);
}

const isMain =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));

if (isMain) {
  runCli().catch((err) => {
    console.error(`HIBA: ${String(err?.message || "NOTARY_FUTASI_HIBA")}`);
    process.exit(1);
  });
}

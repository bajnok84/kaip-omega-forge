#!/usr/bin/env node
/**
 * KAIP v5.4 — Sync-Mesh Pull (egyiranyu SSOT olvasas sync/mesh agrol Drive nelkul).
 * DLP-szures utan Git Trees API-val max. 1 rolling PR-ben csak a .kaip/GLOBAL_RULES.md fajlt frissiti.
 * AGENTS.md szigoruan erintetlen!
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  STATUSZOK,
  sanitizeAsi06Text,
  scanDlp0Pii,
  sha256Hex,
} from "./dlp_and_policy_gate.mjs";

const ROLLING_BRANCH = "kaip/sync-mesh-rolling";
const GLOBAL_RULES_PATH = ".kaip/GLOBAL_RULES.md";

export function normalizeForSemanticDiff(text) {
  return String(text ?? "")
    .split(/\r?\n/)
    .filter((line) => {
      const trimmed = line.trim();
      if (/^-?\s*Frissítve:/i.test(trimmed)) return false;
      if (/^"frissitve_iso"\s*:/i.test(trimmed)) return false;
      if (/^"utolso_sikeres_sync"\s*:/i.test(trimmed)) return false;
      if (/^-?\s*alappont_sha256:/i.test(trimmed)) return false;
      return true;
    })
    .join("\n")
    .trim();
}

export function buildGlobalRulesContent(syncDigestMd, lkgPointerObj = {}) {
  const cleanDigest = sanitizeAsi06Text(syncDigestMd).trim();
  const rev = sanitizeAsi06Text(String(lkgPointerObj?.rev ?? "Nem igazolt"));
  const ver = sanitizeAsi06Text(String(lkgPointerObj?.verzio ?? "5.4.0"));
  const updated = sanitizeAsi06Text(String(lkgPointerObj?.frissitve_iso ?? "Nem igazolt"));

  return [
    "# KAIP Globális Szabályok (.kaip/GLOBAL_RULES.md)",
    "",
    "> Ez a fájl csak olvasható, automatikusan szinkronizált kivonat a `sync/mesh` ágról.",
    "> Az `AGENTS.md` fájl szigorúan érintetlen marad.",
    "",
    `- Motor verzió: \`${ver}\``,
    `- Revízió: \`${rev}\``,
    `- Frissítve: \`${updated}\``,
    "",
    cleanDigest,
    "",
  ].join("\n");
}

async function ghReq(url, { token, method = "GET", body = null, fetchImpl = fetch }) {
  const res = await fetchImpl(url, {
    method,
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      "User-Agent": "kaip-v5.4-sync-mesh-pull",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  return res;
}

async function syncSingleTargetRepo({ repo, newContent, pat, fetchImpl = fetch }) {
  const baseUrl = `https://api.github.com/repos/${repo}`;
  const repoRes = await ghReq(baseUrl, { token: pat, fetchImpl });
  if (!repoRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `REPO_HTTP_${repoRes.status}` };
  }
  const repoInfo = await repoRes.json();
  const defaultBranch = repoInfo.default_branch || "main";

  const curRes = await ghReq(
    `${baseUrl}/contents/${encodeURIComponent(GLOBAL_RULES_PATH).replace(/%2F/g, "/")}?ref=${encodeURIComponent(defaultBranch)}`,
    { token: pat, fetchImpl }
  );
  if (curRes.status === 200) {
    const curJson = await curRes.json();
    const curText = Buffer.from(curJson.content || "", "base64").toString("utf8");
    if (normalizeForSemanticDiff(curText) === normalizeForSemanticDiff(newContent)) {
      return { repo, statusz: STATUSZOK.NINCS_TALALAT, ok: "NINCS_SZEMANTIKUS_DIFF" };
    }
  } else if (curRes.status !== 404) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `CURRENT_FILE_HTTP_${curRes.status}` };
  }

  const refRes = await ghReq(`${baseUrl}/git/ref/heads/${encodeURIComponent(defaultBranch)}`, {
    token: pat,
    fetchImpl,
  });
  if (!refRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `REF_HTTP_${refRes.status}` };
  }
  const refJson = await refRes.json();
  const baseCommitSha = refJson.object.sha;

  const commitRes = await ghReq(`${baseUrl}/git/commits/${baseCommitSha}`, {
    token: pat,
    fetchImpl,
  });
  if (!commitRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `COMMIT_HTTP_${commitRes.status}` };
  }
  const baseCommit = await commitRes.json();

  const blobRes = await ghReq(`${baseUrl}/git/blobs`, {
    token: pat,
    method: "POST",
    body: { content: newContent, encoding: "utf-8" },
    fetchImpl,
  });
  if (!blobRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `BLOB_HTTP_${blobRes.status}` };
  }
  const blob = await blobRes.json();

  const treeRes = await ghReq(`${baseUrl}/git/trees`, {
    token: pat,
    method: "POST",
    body: {
      base_tree: baseCommit.tree.sha,
      tree: [{ path: GLOBAL_RULES_PATH, mode: "100644", type: "blob", sha: blob.sha }],
    },
    fetchImpl,
  });
  if (!treeRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `TREE_HTTP_${treeRes.status}` };
  }
  const newTree = await treeRes.json();

  const newCommitRes = await ghReq(`${baseUrl}/git/commits`, {
    token: pat,
    method: "POST",
    body: {
      message: "chore(kaip-sync): update .kaip/GLOBAL_RULES.md from sync/mesh",
      tree: newTree.sha,
      parents: [baseCommitSha],
    },
    fetchImpl,
  });
  if (!newCommitRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `NEW_COMMIT_HTTP_${newCommitRes.status}` };
  }
  const newCommit = await newCommitRes.json();

  const rollingRefRes = await ghReq(`${baseUrl}/git/ref/heads/${ROLLING_BRANCH}`, {
    token: pat,
    fetchImpl,
  });
  if (rollingRefRes.status === 200) {
    await ghReq(`${baseUrl}/git/refs/heads/${ROLLING_BRANCH}`, {
      token: pat,
      method: "PATCH",
      body: { sha: newCommit.sha, force: true },
      fetchImpl,
    });
  } else {
    await ghReq(`${baseUrl}/git/refs`, {
      token: pat,
      method: "POST",
      body: { ref: `refs/heads/${ROLLING_BRANCH}`, sha: newCommit.sha },
      fetchImpl,
    });
  }

  const owner = repo.split("/")[0];
  const prsRes = await ghReq(
    `${baseUrl}/pulls?state=open&head=${encodeURIComponent(`${owner}:${ROLLING_BRANCH}`)}`,
    { token: pat, fetchImpl }
  );
  if (prsRes.ok) {
    const openPrs = await prsRes.json();
    if (Array.isArray(openPrs) && openPrs.length > 0) {
      return { repo, statusz: STATUSZOK.SIKERES, ok: "ROLLING_PR_FRISSITVE", pr_url: openPrs[0].html_url };
    }
  }

  const createPrRes = await ghReq(`${baseUrl}/pulls`, {
    token: pat,
    method: "POST",
    body: {
      title: "chore(kaip-sync): Globális szabályok frissítése (.kaip/GLOBAL_RULES.md)",
      head: ROLLING_BRANCH,
      base: defaultBranch,
      body: "Automatikus, egyirányú `sync/mesh` szinkron.\n- Kizárólag a `.kaip/GLOBAL_RULES.md` módosult (`AGENTS.md` érintetlen).\n- 0-PII DLP ellenőrzés: `SIKERES`.",
    },
    fetchImpl,
  });
  if (!createPrRes.ok) {
    return { repo, statusz: STATUSZOK.HIBA, ok: `PR_CREATE_HTTP_${createPrRes.status}` };
  }
  const pr = await createPrRes.json();
  return { repo, statusz: STATUSZOK.SIKERES, ok: "ROLLING_PR_LETREHOZVA", pr_url: pr.html_url };
}

export async function runSyncMeshPull({
  meshDir,
  targetsPath,
  pat = "",
  fetchImpl = fetch,
}) {
  const digestPath = path.join(meshDir, "SYNC_DIGEST.md");
  const pointerPath = path.join(meshDir, "LKG_POINTER.json");

  if (!fs.existsSync(digestPath) || !fs.existsSync(pointerPath)) {
    return {
      statusz: STATUSZOK.HIBA,
      ok: "HIANYZO_SYNC_MESH_FAJLOK",
      uzenet: "HIBA: SYNC_DIGEST.md vagy LKG_POINTER.json hianyzik a sync_mesh/ mappabol",
    };
  }

  const digestRaw = fs.readFileSync(digestPath, "utf8");
  const pointerRaw = fs.readFileSync(pointerPath, "utf8");

  const dlpDigest = scanDlp0Pii(digestRaw);
  const dlpPointer = scanDlp0Pii(pointerRaw);
  if (dlpDigest.statusz !== STATUSZOK.SIKERES || dlpPointer.statusz !== STATUSZOK.SIKERES) {
    return {
      statusz: STATUSZOK.BLOKKOLVA,
      ok: "DLP_TALALAT_SYNC_MESH",
      talalatok: [...dlpDigest.talalatok, ...dlpPointer.talalatok],
      uzenet: "BLOKKOLVA: 0-PII DLP talalat a sync/mesh tartalmaban",
    };
  }

  let pointerObj;
  try {
    pointerObj = JSON.parse(pointerRaw);
  } catch {
    return {
      statusz: STATUSZOK.HIBA,
      ok: "ERVENYTELEN_LKG_POINTER",
      uzenet: "HIBA: az LKG_POINTER.json nem ervenyes JSON",
    };
  }

  const targetsData = fs.existsSync(targetsPath)
    ? JSON.parse(fs.readFileSync(targetsPath, "utf8"))
    : { cel_repok: [] };
  const celRepok = Array.isArray(targetsData?.cel_repok) ? targetsData.cel_repok : [];

  const content = buildGlobalRulesContent(digestRaw, pointerObj);
  const contentSha = sha256Hex(content).slice(0, 16);

  if (!pat || celRepok.length === 0) {
    return {
      statusz: STATUSZOK.SIKERES,
      ok: "SZARAZ_PROBA",
      tartalom_sha16: contentSha,
      uzenet: `SIKERES (SZÁRAZ PRÓBA): DLP tiszta (sha=${contentSha}), célrepók=${celRepok.length}, PAT=${pat ? "van" : "nincs"}.`,
      eredmenyek: [],
    };
  }

  const eredmenyek = [];
  for (const repo of celRepok) {
    eredmenyek.push(await syncSingleTargetRepo({ repo, newContent: content, pat, fetchImpl }));
  }

  const anyError = eredmenyek.some((r) => r.statusz === STATUSZOK.HIBA);
  return {
    statusz: anyError ? STATUSZOK.HIBA : STATUSZOK.SIKERES,
    ok: anyError ? "RESZLEGES_SZINKRON_HIBA" : "SZINKRON_KESZ",
    tartalom_sha16: contentSha,
    eredmenyek,
    uzenet: `SZINKRON ${anyError ? "HIBA" : "SIKERES"}: ${eredmenyek.length} célrepó feldolgozva.`,
  };
}

function parseMeshDirArg(argv) {
  const idx = argv.indexOf("--mesh-dir");
  if (idx >= 0 && argv[idx + 1]) {
    return path.resolve(argv[idx + 1]);
  }
  return path.resolve(process.cwd(), "_sync_mesh_src", "sync_mesh");
}

async function runCli() {
  const meshDir = parseMeshDirArg(process.argv.slice(2));
  const targetsPath = path.resolve(process.cwd(), "kaip", "sync_targets.json");
  const pat = process.env.KAIP_SYNCMESH_PAT || "";

  const res = await runSyncMeshPull({ meshDir, targetsPath, pat });
  if (res.statusz === STATUSZOK.BLOKKOLVA || res.statusz === STATUSZOK.HIBA) {
    console.error(res.uzenet);
    process.exit(1);
  }
  console.log(res.uzenet);
}

const isMain =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));

if (isMain) {
  runCli().catch((err) => {
    console.error(`HIBA: ${String(err?.message || "SYNC_MESH_HIBA")}`);
    process.exit(1);
  });
}

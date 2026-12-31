# SYNC_DIGEST (KaiP v5.4)
FIÓK_ALIAS: FIOK_A | ÁLLAPOT: FUT | REV: 11 | BUNDLE_SHA256: 195d5e225dadebb8 | KÖVETKEZŐ: Folytasd (BOOTCHECK)
Frissítve: 2026-12-31T04:22:45+01:00 | Motor: 5.4.1

## learnings.md (elsőbbségi szabályok és hibalista)
# KaiP v5.2.1 Tanulságok és Szabályok (learnings.md)
Frissítve: 2026-12-24T10:30:00+01:00 | Verzió: `5.2.1` | Osztályozás: `0-PII` | Védelem: `OWASP ASI06`

## 1. Memória- és Kontextuskezelés (v5.2.1)
- **Új SYNC_DIGEST keret (`14 000` kar. / ~3 500 token):** A régi `1 450` karakteres limit mesterséges amnéziát okozott. Az éles keretek: `learnings.md` `3 000` (elsőbbségi), `board.md` `3 000`, `task_plan.md` `3 000`, `findings.md` `2 500`, `progress.md` `2 000`, fejléc `500` kar.; `doGet`/`doPost`/`buildDashboardPayload` plafon `18 000` kar.
- **Sorhatáros vágás:** Félbevágott szavak tilosak; határnál `\n` vágás + `[CSONKOLVA - OLVASD A TELJES FÁJLT]` jelzés kötelező.
- **Meleg/hideg memória:** A `progress.md` és a `board.md` tetején mindig a legfrissebb aktív állapot áll; a lezárt régiek hátra vagy archívumba kerülnek.
- **Nagyobb munkablokkok:** Apró morzsázás helyett fókuszblokkonként 1 komplett, önállóan tesztelhető modul (akár `300–500` sor kód egyben).

## 2. Kvóta és Failover (P0-3)
- **Tilos a mesterséges 80%-os kvótafék:** A rendszer 100%-ig használja az aktív ingyenes keretet, és kizárólag valós limit vagy `HTTP 429` esetén vált failoverre / 2. fiókra (`KaiP_Failover_Radar.gs`).
- **0 Ft szabály:** Fizetős API, felhős GPU vagy zárt SDK nem építhető be; minden CI és futtatás ingyenes rétegen (GitHub Actions, Colab, Spark csak igénynél) marad.

## 3. Öntanuló Scribe-hurok és Memóriavédelem (P0-4, P0-5)
- **Kötelező +1 regressziós teszt:** Minden raj-futás végén a Scribe a `learnings.md` és az `AGENTS.md` `Mistakes` blokk mellett **+1 regressziós tesztesetet** rögzít az `AI/00_core/sync_hub/rule-tests.tsv` fájlba.
- **Tényzár (P0-5):** Drive-művelet vagy fájlgenerálás eredményét kizárólag tényleges végrehajtás és ellenőrzés után szabad késznek jelenteni.
- **Apps Script névtér-szabály:** Egy projektben csak EGY aktív `doGet`/`doPost` backend fájl maradhat; másolatokat Deploy előtt törölni kell.

## 4. Fejlesztés, CI és Mobil Biztonság (P0-1, P0-2)
- **Antigravity Web (`PR/branch-only`):** Autonóm Worker soha nem pusholhat közvetlenül `main`-re; minden módosítás Pull Requesten és Verifier-kapun megy át.
- **Android CI emulátor nélkül:** GitHub Actions Linux runneren `Licensee`, `Detekt`, `ktlint` és `Paparazzi` fut. Play Console `.aab` feltöltés csak emberi `INDÍT` kapu után.
- **0 beégetett titok:** A `KAIP_Iranyitopult_v5.2.html` és a MacroDroid Pro webhook (`KILL_SWITCH`, `Szinkronizálj!`, `INDÍT`) kizárólag `localStorage` / eszközi változó hitelesítést használ.
- **SEJTGYÁR karcsúsítás:** Marad `10/12` aktív sejt; új sejt csak ismétlődő, itt dokumentált szűk keresztmetszetnél nyitható.

## board.md (Raj-tábla és aktív blokkok)
- [2026-12-31T04:00:28+01:00] **Kapu-döntés:** INDÍT (JÓVÁHAGYVA) - éles kiadás engedélyezve

# KaiP v5.2.2 Közös Tábla (board.md)
Frissítve: 2026-12-27T18:31:00+01:00 | Állapot: `v5.2.2_ZÁRT_ALAP` | `KILL_SWITCH: OFF` (`FUT`) | Kapu: `INDÍT (JÓVÁHAGYVA)` | Kvóta: **100% keret + valós 429 failover**

## Aktív prioritások (Meleg memória — 2026-12-27)
- **Nyitott rendszerjavítás (`Radar v5.2.3`):** `KaiP_Failover_Radar.gs` csonkolás-védő frissítése (3 bulletnél rövidebb/törött LLM-válasznál nincs felülírás, automatikus Groq/OpenRouter failover) + záró kék `Szinkronizálj!`.
- **Fázis 4 — `Mi` Android app (`KÖVETKEZŐ / AKTÍV`):** 5 soros Brief + Kotlin/Compose (`Room`, `DataStore`, `Google Tink`, `Google Play Billing`, `Haze`, `Vico`) + emulátor nélküli GitHub Actions CI (`Licensee`, `Detekt`, `ktlint`, `Paparazzi`) + `INDÍT` kapus Play Console `.aab` / Obtainium `.apk`.
- **Új aktív termékek (Fázis 4):** `ArSzem-v1.0.apk` (`arszem_emblem_qa_report.json` `PASS`), `AcélCheck AR` (kliensoldali STEP/IFC/GLB/STL/OBJ + Fotó-PnP PWA), `LED Reklámtábla Pro`.
- **Aktív melléksávok:** `KaiP_CAD_Pro`, `PénzCsalogató`, `Élő ÁrRadar`, `ZIK v4.0`.

## Lezárva (v5.2 – v5.2.2 | 100% Szinkron & Tiszta Drive)
- **Kétfiókos `10/10` készség-szinkron (`KÉSZ`):** Mindkét Google-fiók azonos 9 nyílt `kaip-*` `v5.2` + izolált `kaip-privat-profil` csomaggal fut; régi `ain-*` kikapcsolva; `Folytasd` staféta `PASS`.
- **Drive & Scribe zárás (`KÉSZ`):** `SKILLS_BUNDLE_LATEST.json` (`v5.2_FULL_MIRROR`) ↔ `SKILLS_MANIFEST.json` SHA-1 100% egyezés (`4f0b5b665e...`); `skills_mirror/` (csak a 9 `kaip-*`), `sync_hub/` (régi maradványok archiválva) és `staging/` (`0` fájl) tiszta; `rule-tests.tsv` **`15/15 PASS`** (`RT-15`); `MODEL_RANKING.json` **`v5.2.2`** (4/4 ingyenes ág).
- **Alaprendszer 1–5. lépés (`KÉSZ`):** `kaip-kozpont` / `kaip-atadas` (`14 000` kar.), `KaiP_Backend_v5.2.1.gs` (Ver. 25, GitHub `sync_mesh` `OK`), `KaiP_Failover_Radar.gs` `v5.2.2` (0 kulcsos: HN API + GitHub + RSS), MacroDroid Pro 3 gomb (`If Megerősítéssel`), `Awesome Android` 0-PII kivonat (`AI/04_knowledge/`).

## Parkolópályán (Hideg memória)
- `KAIP_Iranyitopult_v5.2.html` telefonos bekötése + `backend_state/state.json` frissítése (halasztva).
- `video_diag_queue.md` (4 decemberi videó — döntésre vár / archiválható).
- `D_Vasfront` (`ON_HOLD`), `google/gnm` (parkolóban), `SEJTGYÁR` 11–12. sejt (`10/12` aktív), `Firebase Spark` (csak igény esetén).

## task_plan.md (aktuális lépésterv)
# KaiP v5.2.2 Feladatterv (task_plan.md)
Frissítve: 2026-12-27T18:32:00+01:00 | Verzió: `5.2.2` (`v5.2.2_ZÁRT_ALAP`) | Osztályozás: `0-PII` | Kvóta: **100% keret + valós 429 failover**

## 1. Lezárt alaprendszer és kétfiókos szinkron (100% PASS)
- [x] **Alaprendszer 1–5. lépés:** `kaip-kozpont` / `kaip-atadas` (`14 000` kar. `SYNC_DIGEST`), `KaiP_Backend_v5.2.1.gs` (Ver. 25, GitHub `sync_mesh` `OK`), `KaiP_Failover_Radar.gs` `v5.2.2` (0 kulcsos: HN API + GitHub + RSS), MacroDroid Pro 3 gomb (`INDÍT` jóváhagyva), `KILL_SWITCH: OFF` (`FUT`).
- [x] **2. fiók készség-szinkron (`10/10 PASS`):** Mind a 9 nyílt `kaip-*` `v5.2` készség és az izolált `kaip-privat-profil` aktív mindkét fiókban (régi `ain-*` kikapcsolva); `Folytasd` staféta `PASS`.
- [x] **Drive & Scribe zárás:** `SKILLS_BUNDLE_LATEST.json` (`v5.2_FULL_MIRROR`) ↔ `SKILLS_MANIFEST.json` SHA-1 100% egyezés (`4f0b5b665e...`); `skills_mirror/`, `sync_hub/` és `staging/` (`0` fájl) tiszta; `rule-tests.tsv` **`15/15 PASS`** (`RT-15`); `MODEL_RANKING.json` **`v5.2.2`** (4/4 ingyenes ág).

## 2. Utolsó nyitott rendszerjavítás (Záró lépés)
- [ ] **`KaiP_Failover_Radar.gs` `v5.2.3` (csonkolás-védelem):** 3 bulletnél rövidebb vagy megszakadt LLM-válasznál nincs `napi_radar.md` felülírás, hanem automatikus failover (Groq / OpenRouter) + 1× `frissitNapiRadar()` éles futtatás.
- [ ] **Záró kék `Szinkronizálj!`:** A friss `2026-12-27` memóriafájlok (`progress.md`, `board.md`, `task_plan.md`) beolvasása a `SYNC_DIGEST.md`-be és a GitHub `sync_mesh/` repóba.

## 3. Fázis 4 — Termék- és CI-sáv (`AKTÍV`)
- [ ] **`Mi` Android app:** 5 soros Brief + Kotlin/Compose alap (`Room`, `DataStore`, `Google Tink`, `Google Play Billing`, `Haze`, `Vico`) + emulátor nélküli GitHub Actions CI (`Licensee`, `Detekt`, `ktlint`, `Paparazzi`) + `INDÍT` kapus Play Console `.aab` / Obtainium `.apk`.
- [ ] **Új aktív termékek:** `ArSzem-v1.0.apk` (`arszem_emblem_qa_report.json` `PASS`), `AcélCheck AR` (kliensoldali STEP/IFC/GLB/STL/OBJ + Fotó-PnP PWA), `LED Reklámtábla Pro`.
- [ ] **Aktív melléksávok:** `KaiP_CAD_Pro`, `PénzCsalogató`, `Élő ÁrRadar`, `ZIK v4.0`.

## 4. Halasztott / nem blokkoló tételek
- [~] `KAIP_Iranyitopult_v5.2.html` telefonos bekötése + `backend_state/state.json` frissítése (`v3.3.5` → `v5.2.2`).
- [~] `video_diag_queue.md` (4 decemberi videó — döntés / archiválás).

## findings.md (ellenőrzött tények és verziók)
# KaiP v5.2.1 — Rendszertérkép és Ellenőrzött Tények (findings.md)
Frissítve: 2026-12-24T10:30:00+01:00 | Verzió: `5.2.1` (Production Baseline) | Besorolás: `0-PII` | Mód: `0 Ft / 0 terminál`

## 1. Valós Mappatérkép (`AI/00_core` – `AI/99_archive`)
| Mappa útvonal | Szerepkör és tartalom | Szinkron / Hozzáférés |
| :--- | :--- | :--- |
| `AI/00_core/memory/` | Aktív memória (`learnings.md`, `board.md`, `task_plan.md`, `findings.md`, `progress.md`) | SyncMesh (SHA-1) + GitHub `sync_mesh/` |
| `AI/00_core/sync_hub/` | Kétfiókos szinkronközpont (`SYNC_DIGEST.md`, `sync_manifest.json`, `rule-tests.tsv`) | SyncMesh + 1./2. fiók Handover |
| `AI/00_core/scripts/` | Aktív backendek (`KaiP_Backend_v5.2.1.gs`, `KaiP_Failover_Radar.gs`, `KaiP_KillSwitch_Guard_v5.1.js`) + `legacy_scripts/` | Böngészős WebApp Deploy (Ver. 25) |
| `AI/00_core/skills_mirror/` | Aktív Gemini készségek tükörpéldányai (`v5.2`) | Rendszer-szinkron |
| `AI/00_core/backend_state/` | Állapotfájlok (`state.json`, `kaip_naplo.txt`, `Hangbank/`, `.bak`) | LockService + `isTrashed()` védelem |
| `AI/00_core/private_sync/` | Zárt személyes profil (`kaip-privat-profil_MASTER.md`) | **ZÁRT MAPPA** — 0 GitHub / `sync_hub` szivárgás |
| `AI/02_products/` | Kiadott termékek (`iranyitopult/KAIP_Iranyitopult_v5.2.html`) | Felhasználói / Kliens |
| `AI/04_knowledge/` | Tudásbázis és NotebookLM forrásanyagok | Csak olvasás / Kutatás |
| `AI/99_archive/` | Kivezetett, felülírt vagy duplikált fájlok (törlés nélkül) | Archívum |

## 2. Backend v5.2.1 Ellenőrzött Paraméterek
- **`DIGEST_MAX_CHARS`:** `14 000` kar. (~3 500 token) — fájlonkénti keret: `learnings` `3000`, `board` `3000`, `task_plan` `3000`, `findings` `2500`, `progress` `2000`, fejléc `500`.
- **Olvasási plafonok:** `DOGET_DIGEST_MAX_CHARS: 18 000`, `MEMORY_READ_MAX_CHARS: 12 000`.
- **Időzítő:** 5 perces `scheduledSyncMeshV52` (SHA-1 ciklusvédelem + GitHub push).

## 3. Kanonikus Biztonsági Kapuk (`P0-1` – `P0-5`)
- **P0-1 (0-PII):** Nyílt memóriában és klienskódban tilos PII, API-kulcs vagy `AUTH_TOKEN`; minden kérés `POST` JSON törzsben, `localStorage` hitelesítéssel utazik.
- **P0-2 (Nem destruktív):** Végleges törlés helyett `.bak` vagy `AI/99_archive/`; élesítés előtt emberi `INDÍT` kapu.
- **P0-3 (100% kvóta):** Nincs mesterséges 80%-os fék; váltás csak valós limit / `HTTP 429` esetén.
- **P0-4 (Memóriavédelem):** `OWASP ASI06` szűrés + `+1` regressziós teszt a `rule-tests.tsv`-be.
[CSONKOLVA - OLVASD A TELJES FÁJLT]

## progress.md (legfrissebb haladás)
- [2026-12-31T04:00:28+01:00] **Döntés:** INDÍT (JÓVÁHAGYVA) - éles kiadás engedélyezve

# KaiP v5.2.2 Haladási Napló (progress.md)
Frissítve: 2026-12-27T18:29:00+01:00 | Rendszerverzió: `5.2.2` (`v5.2.2_ZÁRT_ALAP`) | Állapot: `FUT`

## 2026-12-26 / 2026-12-27 — Kétfiókos 10/10 Szinkron, Takarítás & Fázis 4
- **2. fiók készség-szinkron (KÉSZ — `10/10` PASS):** Mind a 9 nyílt `kaip-*` `v5.2` készség és az izolált `kaip-privat-profil` aktív mindkét fiókban (régi `ain-*` kikapcsolva). `SKILLS_BUNDLE_LATEST.json` (`v5.2_FULL_MIRROR`) ↔ `SKILLS_MANIFEST.json` SHA-1 100%-ban egyezik (`bundle_sha1: 4f0b5b665e...`).
- **Drive & Scribe zárás (KÉSZ):** `skills_mirror/` (csak a 9 `kaip-*`), `sync_hub/` (régi maradványok archiválva) és `staging/` (`0` fájl) tiszta. `rule-tests.tsv` **`15/15 PASS`** (`RT-15`). `MODEL_RANKING.json` **`v5.2.2`** friss (4/4 ingyenes ág). `SYNC_DIGEST.md` + GitHub `sync_mesh/` push `OK`.
- **Új aktív termékek (Fázis 4):** `ArSzem-v1.0.apk` (`arszem_emblem_qa_report.json` `PASS`), `AcélCheck AR` (kliensoldali STEP/IFC/GLB/STL/OBJ + Fotó-PnP PWA), `LED Reklámtábla Pro`.
- **Nyitott javítás (`Radar v5.2.3`):** A `2026-12-27 04:43` `napi_radar.md` Gemini-válasza csonkolódott (`273` B); csonkolás-védő + Groq/OpenRouter failover javítás készül (`KaiP_Failover_Radar.gs` `v5.2.3`).

## 2026-12-21 / 2026-12-25 — Alaprendszer (Hideg memória, 5/5 KÉSZ)
- `kaip-kozpont` / `kaip-atadas` (`14 000` kar., 100% kvóta + 429 failover), `KaiP_Backend_v5.2.1.gs` (Ver. 25), `KaiP_Failover_Radar.gs` `v5.2.2` (0 kulcsos: HN API + GitHub + RSS), MacroDroid Pro 3 gomb (`INDÍT` jóváhagyva `2026-12-25`). `KAIP_Iranyitopult_v5.2.html` bekötése halasztva; `D_Vasfront` és `google/gnm` parkolóban.

## Következő mérföldkő
1. `KaiP_Failover_Radar.gs` `v5.2.3` (csonkolás-védelem) élesítése + záró kék `Szinkronizálj!`.
2. Fázis 4: `Mi` Android app (5 soros Brief + Kotlin/Compose + emulátor nélküli CI) és `ArSzem` / `AcélCheck AR` sávok.

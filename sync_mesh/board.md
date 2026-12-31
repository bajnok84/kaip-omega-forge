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
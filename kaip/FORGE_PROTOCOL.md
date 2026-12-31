# KAIP v5.4 — GitHub Actions + Node 24 ESM Protokoll

Verzió: `5.4.0` | Osztályozás: `0-PII` | Költségkeret: `0 Ft` | Havi CI-keret: `450 perc/hó`

## 1. Alapelvek (P0 tűzfal és No-Regresszió)
- **P0-1 (0-PII tűzfal):** Tilos bármilyen személyes adat, e-mail, telefonszám, VIN, céges adat, titkos kulcs vagy felhasználónév rögzítése.
- **P0-2 (Ágkezelés és emberi `INDÍT`):** Közvetlen push tilos a `main` és a `sync/mesh` ágakra. Minden módosítás külön ágról, Pull Requesten keresztül történik, emberi `INDÍT` jóváhagyással.
- **P0-3 (0 Ft és kettős Fail-Closed `KILL_SWITCH`):** Csak natív Node 24 ESM (`.mjs`), `0` külső npm-függőség, `0` fizetős API (`HTTP 402` azonnali tiltás, `:free` modell-allowlist, `Retry-After` és 60 perces Circuit Breaker).
- **P0-4 (OWASP ASI06 memóriavédelem):** A láthatatlan `U+E0000`–`U+E007F` Unicode karakterek eltávolítása kötelező; a külső adatok `UNTRUSTED_DATA` JSON-borítékban maradnak. A `kaip/learnings.md` fájlba csak `1–3` soros, parancsmentes, tényalapú tanulság kerülhet.
- **P0-5 (Tényzár és egységes státuszok):** `SIKERES`, `HIBA`, `Nem igazolt`, `bizonytalan`, `JÓVÁHAGYVA`, `VISSZADOBVA`, `BLOKKOLVA`, `NINCS TALÁLAT`, `ELUTASÍTVA`. Sor-életciklus: `VÁRAKOZIK_INDÍT`, `ELFOGADVA`, `ELUTASÍTVA`, `LEJÁRT`.
- **Alkotmány-immutabilitás:** A `kaip-kozpont`, `kaip-valosag-pajzs`, `P0*` és `AGENTS.md` útvonalak módosítása és bármilyen végleges törlés kód-szinten tiltott.
- **No-Regresszió:** A meglévő `AGENTS.md`, `lanes/`, `contracts/` és a korábbi munkafolyamatok érintetlenek maradnak.

## 2. Kettős Fail-Closed `KILL_SWITCH` őr
Minden workflow első munkalépése a `scripts/kaip/kill_switch_guard.mjs`:
1. `KAIP_KILL_SWITCH === 'ON'` repóváltozó esetén azonnali `BLOKKOLVA`.
2. Kizárólag a GitHub API `contents/KILL_SWITCH.ON?ref=main` végpontját ellenőrzi (helyi checkoutból soha).
3. Csak az egyértelmű `HTTP 404` jelent engedélyezett futást; `HTTP 200`, bármilyen más státusz vagy hálózati hiba esetén Fail-Closed `BLOKKOLVA` (`0` írás, `0` külső hívás).

## 3. Az 5 nevesített GitHub Actions workflow (`450 perc/hó`)
| Workflow | Havi keret | Trigger | Timeout | Szerep |
| :--- | :---: | :--- | :---: | :--- |
| `kaip-radar-hunter.yml` | `120 perc/hó` | `schedule` (6 óránként) + `workflow_dispatch` | `3 perc` | 0-tokenes forrásgyűjtés, ASI06 tisztítás, ASI04 tranzitív licenc-kapu (`kaip/radar_raw/`) |
| `kaip-forge-pipeline.yml` | `170 perc/hó` | `workflow_run` (`kaip-radar-hunter` sikeres) + `workflow_dispatch` | `5 perc` | `KOVÁCS` (`:free`), 1. Policy-kapu, vak `ELLENŐR` (`pontszam_kovacs` törlése), sorba állítás |
| `kaip-forge-notary.yml` | `10 perc/hó` | `workflow_dispatch` (`forge_id`, `payload_sha256`, `dontes`) | `3 perc` | SHA-egyezés, 2. Policy-kapu, Alkotmány-védelem, PR-nyitás vagy 90 napos tiltólista |
| `kaip-sync-mesh-pull.yml` | `50 perc/hó` | kizárólag `push: branches: [sync/mesh]` | `3 perc` | Egyirányú SSOT olvasás Drive nélkül, DLP, rolling PR csak `.kaip/GLOBAL_RULES.md`-re |
| `kaip-rule-tests.yml` | `100 perc/hó` | `pull_request` + `workflow_call` | `2 perc` | Kötelező `kaip-rule-tests` job: `rule-tests.tsv` + Node 24 egységtesztek |

## 4. Egyirányú `sync/mesh` adatáramlás
- A külső Apps Script motor DLP-szűrt pillanatképet tol a `sync/mesh` ág `sync_mesh/` mappájába (`SYNC_DIGEST.md`, `LKG_POINTER.json`).
- A GitHub Actions oldal **soha nem olvas közvetlenül Google Drive-ot**, és **soha nem ír vissza** a Drive-ra.

## 5. `OWASP ASI04` tranzitív licenc-kapu
- Engedélyezett SPDX-lista: `MIT`, `Apache-2.0`, `CC0-1.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`.
- Hiányzó lockfile/manifest (`package-lock.json`, `requirements.txt`, `pyproject.toml`, `Cargo.lock`, `go.mod`), feloldhatatlan függőség, `AGPL`, `GPL`, `Hunyuan3D` vagy EU-blokk esetén a döntés automatikusan `ELUTASÍTVA`.

## 6. Kovács -> Vak Ellenőr -> Notary lánc
- `KOVÁCS` rubrika: `G0` bináris kizárás + `Szorzó 30 + Bizonyított kód 25 + 0 Ft/mobil 20 + Újdonság 15 + Karcsúsítás 10` (küszöb `>= 85/100`), kötelező `1-be-1-ki` kiváltott elem és 3 bukási mód.
- A vak `ELLENŐR` eltérő `:free` modellen fut, és a szkript fizikailag törli a `pontszam_kovacs` mezőt a bemenetéből (`0` szerkesztés, max. `2` kör).
- A sor plafonja `<= 5` aktív elem, `rev` optimista zárral és `7–14` napos TTL-lel (`lejarat_iso`).
- 3 egymást követő emberi `ELUTASÍTVA` döntés létrehozza a `HUNTER_PAUSED.ON` fájlt auditig.

# Copertura del Molise — mappa di rilevamento

**Data:** 22 agosto 2026 · `pipeline/rileva_tutti.py` · `data/rilevamento.json`

## Copertura: 128 comuni su 136 — **94,1%**

| Adattatore | Comuni | Quota |
|---|---|---|
| **halley_zf** | 74 | 54.4% |
| **urbi** | 42 | 30.9% |
| NON RILEVATO | 8 | 5.9% |
| **municipium** | 8 | 5.9% |
| **halley_eg** | 4 | 2.9% |

### Come ci siamo arrivati

| Passo | Copertura |
|---|---|
| Primo sweep | 83,1% |
| Fix normalizzazione URL | 88,2% |
| **Adattatore Municipium** | **94,1%** |

## ⚠️ Due bug che valevano 15 comuni

**1. Normalizzazione URL (7 comuni).** Il campo `sito_istituzionale` dell'IPA non
è sempre un host nudo: contiene a volte lo schema (`https://comune.x.it/`), a
volte un path (`egov.hseweb.it/bonefro/hh/`). Anteporre `https://` a cieca dà
`https://https://…` e un falso *"irraggiungibile"*. Fra le vittime c'era
**Campomarino, che avevamo ingerito con successo pochi minuti prima**: è quella
contraddizione ad aver fatto scattare il sospetto.

**2. Adattatore mancante (8 comuni).** I comuni Municipium risultavano
«fornitore non riconosciuto» semplicemente perché non c'era codice per leggerli.

## Municipium: l'unico fornitore con una vera API

Nessuno scraping. Ogni comune espone JSON pubblico senza autenticazione su
`https://<slug>-api.municipiumapp.it`:

| Endpoint | Contenuto |
|---|---|
| `/api/v2/news` | 50 news più recenti, con `content` HTML integrale |
| `/api/v2/news/<id>` | dettaglio con `attachments` (PDF) |
| `/api/v2/events` | eventi |

**La scadenza si estrae dal testo dell'API, spesso senza aprire un PDF.**
Su Acquaviva Collecroce: 2 news su 50 con scadenza, entrambe agganciate dal testo
— *«dovrà pervenire entro e non oltre le ore 10.00 del giorno 31.03.2026
(termine perentorio)»*.

⚠️ **L'API non pagina.** `page`, `per_page`, `limit`, `offset` restituiscono tutti
le stesse 50 news. Si vede il flusso corrente, non l'archivio — coerente con la
scelta di progetto, ma va saputo.

⚠️ **I bandi non hanno una sezione propria: vivono come news.** Il triage sul
titolo qui conta più che altrove, non meno.

## Gli 8 comuni ancora scoperti

**Irraggiungibili (3)** — certificati scaduti o timeout, da ritentare:

- Bonefro — `egov.hseweb.it/bonefro/hh/`
- Carovilli — `www.comunecarovilli.is.it`
- Pietrabbondante — `www.comunepietrabbondante.is.it`

**Fornitore non riconosciuto (5)**:

- Campobasso — `www.comune.campobasso.it`
- Cerro al Volturno — `https://comune.cerroalvolturno.is.it/i/`
- Civitanova del Sannio — `www.comune.civitanovadelsannio.is.it`
- Salcito — `www.comunedisalcito.it`
- Venafro — `www.comune.venafro.is.it`

Fra questi **Campobasso**, il capoluogo: risponde in JavaScript e richiede un
browser headless. Pesa da solo quanto decine di comuni, quindi vale più dei
sette rimanenti messi insieme.

E **Bonefro** (`egov.hseweb.it`) resta indizio di una famiglia minore.

## Nota sull'ingestione in corso

La sweep di ingestione completa è partita **prima** che Municipium esistesse:
lavora sulla mappa a 120 comuni. Gli 8 Municipium vanno raccolti con una seconda
passata — l'ingestione è idempotente (dedup per `url_hash` e `contenuto_hash`),
quindi rilanciarla non duplica nulla.

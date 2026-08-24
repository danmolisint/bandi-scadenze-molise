# Pipeline e database — esito

**Data:** 22 agosto 2026
**Artefatti:** `db/001_schema.sql` · `pipeline/store.py` · `pipeline/ingest.py`
· `data/gazetteer_comuni.json` · `data/molise.db`

## Cosa esiste ora

Il progetto non è più un insieme di sonde: **la pipeline gira end-to-end e scrive
in un database**, dagli 8 stadi del design.

### Prima esecuzione reale — 6 comuni, 2 fornitori

| | |
|---|---|
| Comuni in anagrafica | **136** (gazetteer completo, codici ISTAT) |
| Documenti ingeriti | **1.838** |
| Aperti dopo triage | **32** |
| **Download risparmiati dal triage** | **98%** |
| Doppioni intercettati per contenuto | 3 |
| Fatti estratti | 3 scadenze |

## Il gazetteer è fatto: 136/136

Era «l'investimento con più ritorno del progetto» (Sez. 4 del design) ed è
chiuso. Elenco ufficiale ISTAT incrociato col censimento: **136 comuni abbinati
su 136, zero residui**. Ogni comune ha il suo codice ISTAT come chiave primaria.

## Lo schema fa rispettare i vincoli, non li documenta soltanto

- **Provenance**: `fatto.documento_id` è NOT NULL con FK, `documento.url` è NOT
  NULL. Verificato a valle: **0 fatti orfani, 0 documenti senza URL**. Un fatto
  senza fonte è impossibile per costruzione, non per disciplina.
- **GDPR** (Sez. 7): il database **non ospita i documenti**. Solo metadati, hash,
  URL, e un contesto di 400 caratteri a giustificazione del fatto estratto.
  Il campo `fine_pubblicazione` porta il termine legale dell'albo, preso dal CSV
  Halley: su 1.747 documenti con termine noto, **1.649 sono già scaduti** e 98
  ancora pubblicabili. La regola è un dato, non un promemoria.
- **Decadimento** (Sez. 8): la vista `bandi_aperti` filtra
  `valore_data >= CURRENT_DATE`. Le 3 scadenze trovate sono del 2025 → **la
  vista è vuota, ed è corretto che lo sia**. Spostando la soglia al 2024 i record
  compaiono: il meccanismo funziona, semplicemente non ci sono bandi aperti in
  questi 6 comuni oggi.
- **Review gate**: sopra 0,80 di confidenza si pubblica, sotto si accoda. La
  priorità è `danno se sbagliato × incertezza` — verificato che a parità di
  confidenza una *scadenza* (danno 1,0 → priorità 0,45) scavalca un *oggetto*
  (danno 0,2 → 0,09). E un fatto in coda **non compare nella vista pubblica**
  finché non è rivisto.
- **Vuoto ≠ rotto**: `salute_fonti` distingue `ok` da `vuoto` da `errore`.
  Acquaviva d'Isernia risulta `vuoto`, non fallito — non ha bandi, ed è un fatto.

## Il triage vale il 98%

Su 1.838 documenti ne sono stati aperti **32**. Il filtro è una regexp su titolo
e nome file (`bando|avviso|concorso|…` in positivo, `capitolato|planimetria|
computo|verbale|…` in negativo): **nessun LLM, nessun costo**. Conferma quanto
emerso dal benchmark OCR — il lavoro non è leggere i documenti, è non aprirli.

## Due difetti trovati facendola girare

1. **DDL: statement scartati dal commento.** Il caricatore dello schema saltava
   ogni statement preceduto da una riga di commento — cioè quasi tutte le tabelle.
   Corretto togliendo i commenti invece di scartare lo statement.
2. **Dedup per URL non basta.** Lo stesso `BANDODICONCORSO.pdf` compariva come
   **5 documenti distinti**: gli URL URBI contengono token per-istanza (`AEFH=…`),
   quindi `url_hash` differisce anche per file identici. Senza correzione, la
   stessa scadenza veniva contata 5 volte. Aggiunto lo stadio di **dedup per
   `contenuto_hash`**: 5 fatti → 3, con 3 doppioni intercettati.
   *Lo schema prevedeva già il campo; la pipeline non lo popolava.*

## Portabilità: una sola fonte di verità

Lo schema canonico è **PostgreSQL** (`db/001_schema.sql`). `store.py` lo traduce
in SQLite per girare in locale senza installare nulla. Il codice applicativo non
sa su quale dei due scrive, quindi il passaggio a Postgres non richiede riscritture.

## ⚠️ Aperto: dove va il database

Supabase è **bloccato**: il piano free dell'organizzazione *Fior di Loto snc*
ammette 2 progetti attivi e sono occupati dal gestionale e da `fdl-test`.
Non ho toccato nessuno dei due. Sul Mac non c'è Postgres, né Docker, né driver.

Oggi la pipeline scrive su `data/molise.db` (SQLite), che va benissimo per
svilupparla ma non per servirla.

## Prossimi passi

- [ ] Decidere l'hosting del database (vedi sopra)
- [ ] Adattatore Halley `EG0/*.HBL` — il buco di copertura più grande
- [ ] Adattatore Traspare (10+ comuni, istanze per C.U.C.)
- [ ] Estendere l'ingestione a tutti i comuni riconosciuti
- [ ] Schedulazione: la pipeline gira a mano, deve girare da sola
- [ ] Newsletter (Sez. 6) — senza distribuzione il database non è un riferimento

---

## Aggiornamento 22/08 — tre adattatori collegati + rilevamento automatico

`ingest.py` ora **rileva da solo il fornitore** leggendo la homepage (e, in
ricaduta, la pagina trasparenza), e instrada su uno dei tre ingestori.
Senza questo, estendere a 136 comuni sarebbe rimasto un lavoro manuale.

### Seconda esecuzione — 6 comuni

| | prima | ora |
|---|---|---|
| Documenti | 1.838 | **2.144** |
| Download risparmiati dal triage | 98% | **99%** |

### ⚠️ "Vuoto" può essere un fallimento di scoperta travestito

La regola *vuoto ≠ rotto* è giusta, ma ha un terzo caso che il primo giro non
distingueva: **discovery incompleta**.

| Comune | Prima | Ora | Causa |
|---|---|---|---|
| Agnone | 39 (via EG) | **643** (via zf) | il portale zf non era linkato dalla homepage |
| San Biase | 0 — *dichiarato «vuoto»* | **105** | idem |

San Biase era stato registrato come `vuoto`, cioè «questo comune non pubblica
bandi». **Falso**: pubblica, e l'adattatore non trovava il portale. Un falso
negativo silenzioso, del genere peggiore — non fa rumore e sembra un dato.

**Correzione applicata:** la scoperta zf ora **sonda per slug** derivato
dall'host (`www.comune.agnone.is.it` → `halleyweb.com/agnone/zf/`), oltre a
cercare i link. E il rilevatore **mette alla prova** la preferenza per zf invece
di limitarsi a dichiararla: prima di ripiegare su EG, tenta davvero la scoperta zf.

Il guadagno misura quanto valeva: Agnone via EG dà 39 documenti con un CSV di
tre colonne; via zf ne dà 643 **con il CSV ricco** (oggetto, numero, ufficio,
date di pubblicazione).

**Da tenere:** prima di registrare `vuoto`, un adattatore dovrebbe aver
esaurito le vie di scoperta. Altrimenti la colonna «salute fonti» mente con
l'aria di dire la verità.

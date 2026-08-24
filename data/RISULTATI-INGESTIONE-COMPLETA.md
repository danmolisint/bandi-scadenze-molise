# Ingestione completa — 110 comuni, 22.042 documenti

**Data:** 22 agosto 2026 · `pipeline/ingest.py --tutti` · durata ~2h

## Il numero che conta: **bandi aperti = 0**

Su 22.042 documenti, la vista `bandi_aperti` è vuota. Non è un errore della
pipeline — i vincoli funzionano, l'ho verificato. È un limite **strutturale** di
cosa stiamo raccogliendo, e va affrontato prima di costruirci sopra qualsiasi cosa.

## Cosa abbiamo davvero raccolto

| Genere | Sezione | Documenti |
|---|---|---|
| SCHEDA | determine | 16.305 |
| SCHEDA | delibere | 5.092 |
| FILE | Bandi di concorso | 244 |
| FILE | Bandi di gara in corso | 207 |
| FILE | bandi di gara | 89 |
| SCHEDA | Bandi di gara e contratti | 51 |

**Il 97% è metadato di atti amministrativi** (determine e delibere dal CSV
Halley). I file di bando veri sono ~540, di cui **143 aperti** → 25 scadenze,
**tutte già passate**.

Per adattatore: halley_zf 71 comuni / 21.486 doc · urbi 40 / 457 · halley_eg 4 / 99.

## ⚠️ Il problema vero: gli atti parlano dei bandi, non sono i bandi

**1.388 documenti** hanno *bando / avviso / concorso* nel titolo, **519 negli
ultimi 90 giorni**. Sembrerebbe abbondanza. Ma guardando i più recenti:

> `2026-08-21` **Cercemaggiore** — «APPROVAZIONE DELLA PROCEDURA DI GARA MEDIANTE ASTA PUBBLICA…»
> `2026-08-19` **Campomarino** — «Bando "Cultura nei piccoli Comuni" – Approvazione…»
> `2026-08-17` **Pesche** — «AVVISO PUBBLICO PER L'ASSEGNAZIONE DI N. 1 BORSA LAVORO…»

Sono **determine che approvano un bando**, non il bando. Arrivano dal CSV, quindi
sono `SCHEDA`: metadati senza un file da aprire. Dicono *che un bando esiste*,
non *quando scade*.

**Questo è un problema di collegamento**, e nessuno dei quattro adattatori lo
risolve: manca il salto da «determina n. 238 approva un'asta pubblica» al
documento di gara con la sua scadenza.

## Perché le scadenze trovate sono tutte vecchie

Le 25 estratte vanno dal 2004 al 2026-01. Due cause:

1. **Le sezioni mentono.** «Bandi di gara **in corso**» e «Bandi **attivi**»
   contengono archivi: i comuni non archiviano. Già visto su Cercemaggiore (bandi
   del 2016 fra gli "attivi"), qui confermato su scala regionale.
2. **Agosto.** È il mese più fermo della PA italiana. Parte dello zero è
   stagionale e non va scambiato per un difetto del sistema.

## Altri difetti emersi su scala

- **109 allegati morti.** Gli URL Halley `allegato/procedura/...` restituiscono
  **HTTP 200** con dentro *«Errore 5140 – Il File selezionato non esiste»*.
  Un 200 che significa 404: vanno riconosciuti dal contenuto, non dal codice.
  Sono link rotti **sui siti dei comuni**, non nostri — ma li contavamo come
  documenti.
- **5 comuni in errore**: Castropignano e Campochiaro con certificato SSL non
  valido, Monteroduni / Pescolanciano / Provvidenti in timeout. Tutti URBI.
- **23 comuni `vuoto`.** Da riverificare alla luce della lezione precedente:
  «vuoto» può essere discovery incompleta.

## Cosa funziona, e va detto

- **Scala**: 110 comuni in una passata, senza intervento.
- **Triage**: 210 documenti aperti su 22.021 → **99% di download risparmiati**.
- **Dedup per contenuto**: 114 doppioni intercettati.
- **Review gate**: 18 fatti in coda, 7 auto-pubblicati; la coda è ordinata per
  danno × incertezza e la scadenza sta sempre sopra.
- **GDPR**: 21.397 documenti con termine legale dell'albo noto, di cui solo
  **1.128 ancora pubblicabili**. La regola è applicabile su scala.

## Conseguenze sul piano

1. **Il prodotto "bandi aperti" non è ancora servibile.** Va detto ora, non dopo
   aver costruito la newsletter sopra un database vuoto.
2. **La priorità si sposta**: non più «altri adattatori» (siamo al 94% di
   copertura), ma **arrivare dal metadato dell'atto al documento di gara**.
   È il collo di bottiglia unico fra 22.000 documenti e il primo bando pubblicabile.
3. **Filtrare per data all'origine**, mai fidarsi dell'etichetta di sezione.
4. **Riconoscere i 200-che-sono-404** dal contenuto.
5. Le piattaforme di **e-procurement** (Traspare e simili) tornano centrali: se
   le gare vere vivono lì, è lì che stanno le scadenze aperte.

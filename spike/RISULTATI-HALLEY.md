# Adattatore Halley — esito

**Data:** 22 agosto 2026 · Script: `halley_adapter.py` · Costo: zero (nessun LLM)

## Verdetto: funziona sulla variante `zf`, ma Halley non è UN fornitore — è tre

| Comune | Variante | Base trovata | Sezioni |
|---|---|---|---|
| Cercemaggiore | `zf` su `<comune>.halleyweb.it` | ✅ | bandi 10, determine 10, delibere 10 |
| Baranello | `zf` su `halleyweb.com/<slug>` | ✅ | bandi 10, determine 5, delibere 5 |
| Campomarino | `zf` su `halleyweb.com/<slug>` | ✅ | determine 5, delibere 5 |
| Agnone | **`EG0/*.HBL`** | ❌ non supportata | — |
| San Biase | **`EG0/*.HBL`** | ❌ non supportata | — |

Catena completa validata su Cercemaggiore: homepage → portale zf → elenco bandi
→ scheda (campi strutturati + 18 allegati) → PDF → **scadenza**:

> `24.06.2016` — spia: *"entro e non oltre le"*

## Modello di navigazione (variante zf)

```
homepage comune
  └─ portale zf:  https://<host>/<slug>/zf/index.php
     ├─ bandi-di-gara/bandi-di-gara/elenco/sezione/attivi     elenco
     │   └─ .../bando/sezione/attivi/cigBando/<CIG>/serialBando/<N>   scheda
     │       └─ .../allegato/procedura/EG/serialAllegato/<N>          file
     └─ atti-amministrativi/{delibere,determine,ordinanze}
         └─ .../dettaglio/atto/<token>
```

## Le cinque trappole trovate

1. **Encoding ISO-8859-1**, non UTF-8. Decodificare male rompe tutti gli accenti.
2. **Tre varianti di hosting**, non una: `<comune>.halleyweb.it/<slug>/zf/`,
   `halleyweb.com/<slug>/zf/`, e il prodotto **`EG0/*.HBL`** sul dominio del
   comune (Agnone, San Biase) — che è un'applicazione completamente diversa.
3. **Delega all'Unione dei Comuni.** Lo slug del portale NON è sempre il nome del
   comune: San Biase punta a `halleyweb.com/ucmedsann/` — l'Unione dei Comuni
   della Media Valle del Sannio. Derivare lo slug dal nome del comune fallisce.
4. **⚠️ Paginazione, e il volume è molto più grande del previsto.**
   Le sezioni restituiscono 10 righe = *pagina 1*. Cercemaggiore ha
   **758 pagine di determine** (`/index/table-determine-public-page/758`), cioè
   **~7.580 atti in un comune di ~3.700 abitanti.**
5. **L'etichetta della sezione non garantisce la freschezza.** Fra i "bandi di
   gara attivi" di Cercemaggiore ci sono bandi del 2016: il comune non archivia.
   La freschezza va calcolata sulle date, mai dedotta dalla sezione.

## Conseguenza sulle stime di volume — da rivedere

La spec (Sez. 5) stimava «~5 documenti utili/settimana per comune ≈ 35.000/anno».
Il dato reale di **un solo comune piccolo** (7.580 determine d'archivio) dice che:

- il **backfill storico** è di ordini di grandezza superiore al flusso annuale;
- il **triage (stadio 4) non è un'ottimizzazione, è una precondizione**: senza,
  il sistema annega prima di produrre valore;
- conviene **partire dal flusso corrente** (ultimi N mesi) e trattare lo storico
  come progetto separato, se mai.

## Cosa resta da fare su Halley

- [ ] Supportare la variante **`EG0/*.HBL`** — è un adattatore a sé
- [ ] Implementare la paginazione (pattern `.../table-<tipo>-public-page/<N>`)
- [ ] Verificare l'export **CSV** (`atti-amministrativi/<tipo>/csv`): richiede un
      parametro anno. Se funziona, sostituisce lo scraping HTML per gli atti
- [ ] La scadenza NON è nei campi strutturati della scheda: si trova solo nel PDF
      → **l'OCR diventa vincolante per i bandi Halley**, non opzionale
- [ ] Filtro per data all'origine, per non scaricare l'archivio

## Bilancio a due adattatori

| | URBI | Halley |
|---|---|---|
| Varianti di hosting | 2 | **3** |
| Struttura interna | stabile (NodoSel fissi per legge) | stabile dentro la variante |
| Scadenza | nel PDF | nel PDF |
| Paginazione | da verificare | **confermata, profonda** |
| Comuni coperti dall'adattatore | quasi tutti gli URBI | solo la variante `zf` |

Halley è **più frammentato di URBI**. La regola "un adattatore per fornitore"
regge per URBI, ma per Halley è "un adattatore per *prodotto*", e i prodotti sono
almeno due. Il contatto diretto col fornitore (Sez. 9 del design) qui vale ancora
di più.

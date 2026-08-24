# Spike — test end-to-end su 5 comuni

**Data:** 22 agosto 2026 · Script: `test_5_comuni.py` · Dati: `esiti.json`
**Costo:** zero (nessun LLM: la parte falsificabile è *arrivare* al documento)

## Esito

| Comune | CMS / albo | A discover | B list | C documento |
|---|---|---|---|---|
| Cercemaggiore | Halley / Halley | ✅ | ✅ | ❌ |
| Casacalenda | WP-AGID / URBI | ✅ | ✅ | ❌ |
| Baranello | WP-AGID / **Halley** | ✅ | ✅ | ❌ |
| Acquaviva Collecroce | Municipium / HyperSIC | ✅ | ✅ | ❌ |
| Campobasso | ? | ❌ | ❌ | ❌ |

**4 comuni su 5: albo su dominio terzo del fornitore.** Confermato sul campo.

## Cosa ha funzionato

**Stadio A — discovery.** Dalla sola homepage si trova la sezione albo/bandi con
un semplice punteggio a parole chiave: 5-7 candidati su 88-102 link, e il
candidato giusto è sempre in cima. Nessun LLM necessario. **Risolto.**

**Stadio B — listing.** Le pagine di sezione si raggiungono e rispondono.

## Cosa non ha funzionato, e perché

**Stadio C fallisce su tutti e 4.** Ma non per un muro unico: per **quattro
modelli di navigazione diversi**, uno per fornitore.

- **URBI** (`servizionline.<comune>.it/urbi/progs/urp/*.sto`) — la pagina albo
  risponde (72 KB, 167 link) ma è un **albero di navigazione**, non un elenco di
  documenti: serve navigare i nodi (`NodoSel=N`). I file poi si scaricano da un
  endpoint separato (`fecore01.sto?...&FNFH=<nome>.pdf`), pattern già osservato
  nel censimento. Raggiungibile, ma va modellato.
- **apkappa/HyperSIC** (`albo.apkappa.it`) — shell di 6,6 KB con jQuery +
  tablesorter: la tabella si popola via AJAX. Serve trovare l'endpoint dati.
- **Halley** (`<comune>.halleyegov.it/.../trasparenza.html`) — 86 link ma zero
  PDF: altro livello di navigazione sotto.
- **Campobasso** — la homepage non restituisce link utili. Sito JS o protetto.
  Serve browser headless.

## Conclusione: l'assunzione portante è di nuovo da correggere

Il design (Sez. 3 v2) diceva "2-3 scraper per famiglia di fornitore". Il numero
è giusto, **la difficoltà no**: non sono parser HTML statici, sono
**adattatori che modellano la navigazione di un'applicazione** — albero di nodi
per URBI, endpoint AJAX per apkappa, livelli annidati per Halley.

Il lavoro sta **un livello sotto** rispetto a dove il design lo collocava.

**Non è un muro:** il pattern di download URBI è visibile e documentabile, la
tabella apkappa ha un endpoint da trovare. È lavoro, non impossibilità. Ma la
stima "uno scraper AGID e via" della v1 era ottimistica di due ordini di
grandezza, e anche la v2 lo era di uno.

## Conseguenze sul piano

1. **Rivedere al rialzo lo sforzo degli scraper.** Un adattatore per fornitore
   è giorni di lavoro, non ore.
2. **Ordine di attacco per copertura:** URBI (31 comuni rilevati) e Halley (23
   rilevati + 40 probabili) prima. HyperSIC (5) e Campobasso dopo.
3. **Browser headless necessario** almeno per Campobasso — quindi va messo nello
   stack fin da subito, non trattato come eccezione.
4. **Il contatto diretto con i fornitori sale di priorità** (Sez. 9 del design):
   qui non è un'ottimizzazione, è la differenza fra giorni e settimane. Halley e
   URBI insieme coprono la larga maggioranza del Molise.
5. **Confermato lo split CMS/albo:** 13 comuni sono WordPress-AGID in facciata e
   Halley per l'albo (es. Baranello). L'adattatore va scelto sul **fornitore
   dell'albo**, mai sul CMS del sito pubblico.

## Prossimo passo

Prima di scrivere altro codice: **un adattatore URBI completo su un solo comune**,
da albero di nodi fino al PDF con la scadenza dentro. Se quello funziona, si
replica su 31 comuni quasi gratis. Se non funziona, il progetto va ripensato
sull'ipotesi "contatto con i fornitori" invece che sullo scraping.

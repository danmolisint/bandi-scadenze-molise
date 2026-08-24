# Adattatore Halley EG — esito

**Data:** 22 agosto 2026 · Script: `spike/halley_eg_adapter.py`

## Verdetto: funziona. Il buco di copertura più grande è chiuso.

| Comune | Token | Nodi | Sezioni rilevanti | CSV | Schede |
|---|---|---|---|---|---|
| Agnone | `egt82` | 87 | 4 | **34 righe** | 12 |
| San Biase | `egt26` | 84 | 3 | non offerto | 0 (comune vuoto) |

## Il modello

Diversamente dal portale `zf`, qui l'intera Amministrazione Trasparente vive
**sul dominio del comune**:

```
/amministrazione/trasparenza/trasparenza.html          albero
  └─ /EG0/EGSCHTST<nn>.HBL?en=<token>&MESSA=PUBBLICA&SRL=<n>    sezione
     ├─ &MESSA=CSV                                     export della sezione
     └─ /amministrazione/trasparenza/bandi_di_gara/scheda_bando_nuovo_<n>.html
```

## ⚠️ La trappola principale: `en` e `SRL` sono per-comune

Non sono costanti come i `NodoSel` di URBI. Agnone usa `en=egt82` con
`SRL=126` per i bandi di gara; San Biase usa `en=egt26` con `SRL=90` per la
**stessa sezione**. Riusare i valori di un comune su un altro produce **HTTP 502**
— che sembra un guasto del sito ed è invece un parametro sbagliato.

Quindi l'albero va sempre letto, mai indovinato. (È il contrario di URBI, dove
la tassonomia è fissata per legge e i nodi sono stabili ovunque.)

## Terzo export CSV trovato

`&MESSA=CSV` sulla stessa URL restituisce l'export della sezione. Su Agnone:

- **Bandi di gara e contratti** — 28 righe: `OGGETTO_BANDO;CIG_BANDO;LINK_BDNCP`
- **Sovvenzioni e contributi** — 6 righe: `CATEGORIA;TITOLO;SOTTOTITOLO;DATA_PUBBLICAZIONE;DATA_AGGIORNAMENTO;DETTAGLIO`

⚠️ **Magro rispetto al CSV del portale `zf`**: niente scadenza, niente termine di
pubblicazione. Vale come **indice** (e `LINK_BDNCP` aggancia la banca dati
nazionale ANAC), non come sostituto dell'apertura del documento.

Le sezioni senza export rispondono **502**, non 404: il codice HTTP non
distingue "sezione senza CSV" da "guasto". Trattato come *non offerto*.

## Copertura dei fornitori dopo questo adattatore

| Adattatore | Stato | Comuni stimati |
|---|---|---|
| Halley `zf` | ✅ fatto, con CSV ricco | ~40 |
| Halley `EG` | ✅ **fatto ora**, CSV magro | ~23 |
| URBI | ✅ fatto, scraping | ~38 |
| Traspare | ❌ da fare | 10+ |

**Tre adattatori su quattro coprono la larga maggioranza del Molise.**

## Nota: alcuni comuni hanno entrambi i prodotti Halley

Agnone espone sia `EG0/*.HBL` sia `halleyweb.com/agnone/zf/`. Quando succede,
**preferire `zf`**: il suo CSV ha oggetto, numero, ufficio e date di
pubblicazione, mentre quello EG ha tre colonne. La scelta dell'adattatore va
fatta per capacità, non per ordine di scoperta.

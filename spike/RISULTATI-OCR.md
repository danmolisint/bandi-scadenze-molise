# Benchmark OCR — esito

**Data:** 22 agosto 2026 · Script: `ocr_benchmark.py` · Dati: `ocr_benchmark.json`
**Campione:** 82 documenti reali da 5 comuni, due fornitori (URBI 60, Halley 22)

## Verdetto: l'OCR NON è il costo dominante. La stima precedente era sbagliata.

| | quota | |
|---|---|---|
| **Testo nativo** | 67/77 | **87%** |
| **Scansioni** | 10/77 | **13%** — IC 95%: 7,2–22,3% |
| NON-PDF | 5 | scartati |

Per fornitore: URBI 12% di scansioni, Halley 18%.

### Correzione di una stima precedente

Il primo campione (20 PDF presi dalle **homepage**) dava **30% di scansioni** e
aveva portato a scrivere che «l'OCR è il costo dominante» e, per Halley,
«vincolante». **Non regge.** Su documenti veri di albo e bandi la quota è
**13%**, e i due intervalli si sovrappongono appena. Il campione da homepage era
distorto — ma nella direzione opposta a quella che avevo ipotizzato: conteneva
brochure e relazioni scansionate, non gli atti.

**Conseguenza sulla decisione:** con il 13% e una mediana di 3 pagine,
**Tesseract locale basta**. Non serve un vision LLM a consumo, e la spesa OCR
esce dalla lista dei costi rilevanti. La decisione rimandata nella Sez. 5 della
spec si può chiudere sull'opzione gratuita.

## La domanda che conta di più: scadenza senza OCR

| | |
|---|---|
| PDF in testo nativo | 67/77 (87%) |
| …con scadenza estraibile | **14** (21% dei nativi, 18% del totale) |
| Documenti che l'OCR sbloccherebbe | 10 (13%) |

⚠️ **Il 21% va letto bene: non è un fallimento dell'estrazione.**
La maggioranza di questi documenti **non è un bando**: sono allegati — capitolati,
modulistica, determine di aggiudicazione, verbali — che una scadenza non ce
l'hanno per natura. La scadenza vive nel documento *bando*, che è uno solo per
procedura, spesso fra 5-18 allegati.

**È un risultato sul triage, non sull'OCR:** conferma che scaricare tutti gli
allegati è spreco, e che il lavoro vero è **identificare quale allegato è il
bando** prima di aprirlo. Il nome file e il titolo di riga bastano quasi sempre
(`BANDODICONCORSO.pdf`) — cioè è un problema da regole, non da LLM.

## Dimensioni

Mediana 3 pagine, media 5,8, massimo 64. Le 10 scansioni del campione fanno
95 pagine in totale: con Tesseract sono minuti, non ore.

## Bug corretti durante il benchmark

1. **URBI: URL assoluti.** L'adattatore concatenava i parametri del bottone alla
   base anche quando erano già assoluti, generando URL rotti
   (`.../urp/https://comunetermoli.traspare.com/...`). 50 fetch falliti nella
   prima esecuzione. Corretto con rilevamento dell'assoluto.
2. **Campionamento sbilanciato.** I comuni URBI, elencati per primi, saturavano
   il tetto: Halley non veniva mai testato. Corretto intercalando i fornitori.
   *Da ricordare: un campione che sembra grande può coprire una sola sorgente.*

## Scoperta collaterale: esiste un terzo mondo, l'e-procurement

Fra i link dei bandi URBI compaiono piattaforme **esterne**:
`comunetermoli.traspare.com` (Traspare) e rimandi a `cloud.urbi.it/ur2DE001.sto`.

Quindi i "documenti" di una sezione bandi sono di tre generi diversi:
**FILE** (scaricabile), **SCHEDA** (pagina di dettaglio), **ESTERNO**
(piattaforma di terzi). L'adattatore ora li distingue.

⚠️ **Le gare vere migrano sulle piattaforme di e-procurement** (Traspare, Asmecomm,
Net4market…), obbligatorie per legge dal 2024 per gli affidamenti sopra soglia.
Il portale del comune resta l'indice, ma il contenuto vive altrove. È una quarta
famiglia di fonti, non prevista nel design, e va censita.

# Salto atto → documento di gara — esito

**Data:** 22 agosto 2026 · `pipeline/collega_atti.py`

## Il salto funziona

La catena mancante è stata trovata e implementata:

```
elenco atti filtrato per data   ?ricerca=1&dataDal=..&dataAl=..
  └─ /atti-amministrativi/<tipo>/dettaglio/atto/<token>
     └─ /de/attachment.php?serialDocumento=<id>&p7m=1&mosdoc=0
        └─ PDF → scadenza
```

**Esecuzione completa su 71 comuni Halley zf**, finestra 120 giorni:

| | |
|---|---|
| Atti nella finestra | **1.008** |
| Candidati dopo triage | 110 |
| Allegati trovati | 225 |
| Documenti aperti | 161 |
| Scadenze estratte | **39** (23 future) |

### ⚠️ Trappola: `p7m=1` restituisce il PDF

Senza quel parametro si ottiene il contenitore firmato PKCS#7 (`.p7m`), che non è
un PDF e non si apre. **Il nome del parametro dice l'opposto di ciò che fa.**

### Bug corretto: date scritte a parole

`data_iso` parsava solo il formato numerico. «30 luglio 2026» restava con
`valore_data` nullo — e la vista `bandi_aperti` filtra proprio su quel campo,
quindi quei fatti sarebbero rimasti **invisibili per sempre**. Un fatto estratto
ma non mostrabile è peggio di un fatto non estratto. 12 fatti riparati.

## Ma il problema vero è la PRECISIONE, non la copertura

Delle **23 scadenze future** estratte sull'intero campione:

| Cosa sono | Quante |
|---|---|
| Plausibili **termini di presentazione** | **2** |
| Quasi certamente altro | **15** |
| Ambigue | 6 |

**Precisione delle regole: ~9%.** E anche i due "plausibili" reggono poco a un
secondo sguardo: quello di Sepino è «realizzare il progetto … entro il
31.01.2027», cioè un termine di *conclusione*, non di presentazione. La
precisione reale è più vicina a **1 su 23**.

### Composizione del rumore

| Tipo | Quante |
|---|---|
| Fine lavori / conclusione | 7 |
| DURC, validità documento | 5 |
| Durata borsa o contratto, proroghe | 3 |
| Non classificabile a regole | 8 |

Un filtro sul solo DURC toglierebbe il 22% con una riga — ma il resto no:
distinguere «fine lavori» da «termine di presentazione» resta semantica.
Restano **18 candidati** da valutare davvero.

I sette falsi sono tutti dello stesso tipo:

> «è stato acquisito il D.U.R.C. positivo … con **scadenza** validità»
> «il **termine ultimo** per la fine lavori rimane fissato a…»
> «borsa lavoro … per il periodo di sei mesi, con **scadenza**»
> «progetti ammissibili devono riguardare eventi da **concludersi entro il**…»

L'unico vero:

> «invio telematico della proposta progettuale sul Portale Bandi della DGCC
> **entro e non oltre la scadenza del 31/08/2026**» — Campodipietra

**Le regole trovano date vicino a parole-spia. Ma negli atti amministrativi
quelle parole si riferiscono quasi sempre ad altro**: validità di un DURC, fine
lavori, durata di una borsa, proroghe, chiusura di un progetto. Distinguere un
*termine per presentare domanda* da una *scadenza di validità* non è un problema
di pattern: è semantica.

## Dove va messo l'LLM — e finalmente si sa perché

Fin qui abbiamo evitato l'LLM con buoni argomenti: il triage funziona a regexp,
i metadati arrivano dal CSV, l'OCR serve solo al 13%. **Questo invece è il punto
in cui l'LLM guadagna il suo costo**, e per tre ragioni:

1. **È una domanda semantica**, non di pattern. Nessuna lista di parole la risolve.
2. **Il volume è irrisorio.** Non 22.000 documenti: **9 candidati**. Il triage e
   il filtro data hanno già fatto il lavoro sporco. Il costo è trascurabile.
3. **L'errore è asimmetrico.** Pubblicare la scadenza di un DURC come se fosse un
   bando distrugge la fiducia; il progetto vive di quella.

**Forma della domanda** (una per candidato, output strutturato):
> «Questa data è il termine entro cui un cittadino o un'impresa deve presentare
> una domanda/offerta? Oppure è una scadenza di altro tipo (validità documento,
> fine lavori, durata contratto, chiusura progetto)?»

La confidenza restituita alimenta il gate già esistente: sopra soglia si
pubblica, sotto resta in coda.

## Conseguenza sull'architettura

Il disegno della pipeline non cambia: l'LLM entra allo **stadio 5 (extract)**,
esattamente dove il design lo prevedeva, e **solo** sui candidati sopravvissuti
al triage. Quello che cambia è la certezza su *perché* serve — non più
un'assunzione di progetto, ma una misura: 1 vero su 9.

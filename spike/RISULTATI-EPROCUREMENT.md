# E-procurement e ANAC — esito

**Data:** 22 agosto 2026

## La domanda

Le gare vere sono migrate su piattaforme di e-procurement. Esiste una fonte
**nazionale e strutturata** che le raccolga tutte, rendendo inutili gli
adattatori per fornitore?

## Risposta: NO. ANAC non sostituisce lo scraping.

### Cosa ANAC offre davvero

Il portale [dati.anticorruzione.it](https://dati.anticorruzione.it/opendata) è un
CKAN con **API funzionante** (`/api/3/action/package_list`), 70 dataset, licenza
**CC-BY-SA 4.0**. Fra questi, `ocds-appalti-ordinari-<anno>` in standard
**OCDS 1.1** — un file JSON bulk per mese (marzo 2026: **748 MB**).

### I due difetti che lo escludono

**1. È solo post-aggiudicazione.** Su **400 record analizzati, 400 hanno
`awards`**. Zero bandi aperti. Ogni release è marcata `tag: ["tender","award"]`:
il record nasce *dopo* che la gara è stata aggiudicata. Il `tenderPeriod.endDate`
c'è, ma è storia, non una scadenza a cui si può ancora partecipare.

**2. È vecchio di 4 mesi.** L'ultimo aggiornamento OCDS 2026 è dell'**8 aprile**,
con dati fino a marzo. Per un prodotto che vive sulle scadenze aperte, quattro
mesi di ritardo lo rendono inutilizzabile a prescindere dal punto 1.

*(Nota sulla qualità: fra gli esempi si trovano `tenderPeriod` con `startDate`
13/03 **successivo** a `endDate` 10/03 — tipico degli affidamenti diretti
comunicati a posteriori. Il dato va trattato con diffidenza anche per l'analisi.)*

Il dataset `pubblicazioni` è più fresco (6 agosto) ma pesante (CSV 389 MB, JSON
1,9 GB) ed è anch'esso di natura post-pubblicazione.

### A cosa ANAC serve invece

È eccellente per un prodotto **diverso**: analisi storica. *"Chi vince gli
appalti in Molise", "quanto spende ogni comune", "quali imprese ricorrono".*
È un'ottima seconda fase, e nessuno in Molise l'ha fatto — ma non è il prodotto
dei bandi aperti, e non va confuso con esso.

## Traspare — la quarta famiglia, confermata ma piccola

**10 comuni molisani** linkano `traspare.com` dalla homepage (minimo: la
piattaforma si linka di norma dalla sezione bandi, non dalla home):
Belmonte del Sannio, Duronia, Frosolone, Guardialfiera, Miranda, Santa Croce di
Magliano, Sant'Agapito, Sant'Elena Sannita, **Termoli**, Torella del Sannio.
Marginali: asmecomm 1, tuttogare 1.

Tecnicamente: **HTML servito dal server** (niente JS), schede su
`/announcements/<id>`. Un adattatore è fattibile come gli altri due.

⚠️ **Le istanze sono per Centrale Unica di Committenza, non per comune.**
`comunetermoli.traspare.com` è la *C.U.C. Termoli*, che appalta per più comuni —
stesso schema della delega all'Unione dei Comuni già visto su Halley. Quindi un
adattatore Traspare copre **più comuni per istanza**, il che è un vantaggio.

### Trappola di metodo

Il primo censimento dava **107 comuni su 125** per `traspare`. Falso: `traspare`
è sottostringa di *"**traspare**nza"*. Con `traspare\.com` il numero vero è 10.
Stessa trappola per `appalti` (49 → rumore). **Cercare domini, non parole.**

## Conclusione operativa

Nessuna scorciatoia nazionale. La strada resta quella degli adattatori per
fornitore, e l'ordine di priorità per copertura non cambia:

1. **Halley** (63 comuni) — fatto, variante `zf`
2. **URBI** (38) — fatto
3. **Halley `EG0/*.HBL`** — non fatto, è il buco più grande
4. **Traspare** (10+) — non fatto, ma un'istanza copre più comuni

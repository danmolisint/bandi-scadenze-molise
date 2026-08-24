# Piattaforma Molise — Design

**Data:** 22 agosto 2026 · **Versione:** 2 (dopo review avversariale + verifica fattuale)
**Nome di lavoro:** `molise-platform`

> **v2 — cosa è cambiato dalla v1.** Il censimento della v1 era metodologicamente
> sbagliato (vedi Sez. 3): numeri e conclusione operativa corretti. Aggiunte tre
> sezioni che mancavano del tutto e senza le quali il progetto non regge:
> distribuzione (Sez. 6), GDPR (Sez. 7), decadimento e abbandono (Sez. 8).
> Verticale di lancio cambiata da eventi a **bandi**.

---

## 1. Obiettivo e posizionamento

Costruire **l'infrastruttura dati del Molise**: l'unico luogo dove le informazioni
della regione sono raccolte, strutturate e interrogabili.

**Obiettivo primario: asset di reputazione.** Diventare il riferimento del Molise.
La monetizzazione è esplicitamente rimandata e non guida il design.

**Pubblico: tutti** — residenti, imprese, amministratori, turisti, diaspora. Reso
possibile dal fatto che i due pubblici poggiano sugli *stessi dati*: una sagra è
evento per il turista e servizio per il residente. Si scrive il dato una volta,
lo si serve in superfici diverse.

### Cosa NON è

Non è una testata giornalistica AI. Strada valutata e **scartata**:

1. **Google.** Lo *scaled content abuse* è il pattern "molti articoli AI su un
   territorio". Il core update di marzo 2026 l'ha nominato esplicitamente.
2. **Diritto d'autore.** Riscrivere articoli di testate esistenti espone
   sull'art. 15 della direttiva copyright (diritti connessi degli editori).
3. **Posizionamento.** La cronaca la vincono le fonti umane sul territorio.
   Il premio è piccolo: ~290.000 abitanti, mercato pubblicitario già diviso fra
   ~40 testate registrate.

⚠️ **Ma attenzione a cosa si è buttato via con la testata.** Le tre ragioni sopra
sono solide e restano. L'errore della v1 è stato trattare "infrastruttura dati" e
"voce pubblica" come alternative: l'obiettivo *reputazione* richiede entrambe.
Vedi Sez. 6.

### Vincolo normativo

Legge 132/2025 (in vigore dal 10 ottobre 2025): obbligo di trasparenza sui
contenuti generati da IA in ambito editoriale. Ogni contenuto derivato da
estrazione automatica va marcato come tale.

---

## 2. Architettura del core

Spina dorsale: i **136 comuni del Molise**, chiave = codice ISTAT.

| Entità | Fase | Contenuto |
|---|---|---|
| **Comune** | v1 | I 136. Nodo di ancoraggio. |
| **Bando** | v1 | Contributi, avvisi, concorsi. `scadenza` = attributo di prima classe. |
| **Ente** | v1 | Amministrazioni, Regione, ASReM, Pro Loco, GAL |
| Evento | rimandata | Sagre, feste, rievocazioni — vedi problema di approvvigionamento, Sez. 9 |
| Attività | rimandata | Agriturismi, produttori, ristoranti, B&B |
| Luogo | tagliata | Dati statici senza vantaggio di freschezza: è Wikipedia con altro nome |
| Tradizione | tagliata | idem |
| Documento | **non ospitata** | Si linka alla fonte, non si ripubblica mai — vedi Sez. 7 |

Archi: `SI_TROVA_IN`, `ORGANIZZATO_DA`, `EMESSO_DA`, `SCADE_IL`, `RIGUARDA`.

**Storage:** Postgres (Supabase). ~~pgvector~~ rimandato: su dati fortemente
strutturati con universo chiuso, la ricerca semantica è una feature, non una
fondazione.

---

## 3. Censimento delle fonti comunali — ESEGUITO E CORRETTO

Fonte: dataset ufficiale IPA, filtrato su Regione Molise. **136 comuni** + 2
associazioni. 125 siti raggiunti, 11 falliti (certificati scaduti, timeout).

### ⚠️ Errore metodologico della v1

La classificazione v1 usava una catena `if/elif` su firme che **si sovrappongono**,
attribuendo ogni sito alla prima firma incontrata invece che al CMS che lo serve.
In particolare `cloud.urbi.it` compare su 54 siti ma quasi sempre solo come **link
ai servizi online** (anagrafe, pagamenti): 31 di quei 54 sono siti WordPress.
La v1 contava chi *linka* URBI come se fosse *fatto* con URBI.

### Numeri corretti (per CMS che serve la pagina)

| Famiglia | Siti | v1 diceva |
|---|---|---|
| **Halley** | **63** | 30 + 26 separati artificialmente |
| **WordPress + tema AGID ufficiale** (`design-comuni-wordpress-theme`) | **48** | 7 |
| Municipium | 7 | 5 |
| Altro (incl. Campobasso, Salcito) | 7 | 16 |

**Due famiglie coprono l'89%.**

**Il "Fornitore X" è Halley.** `schiocciola.js` è uno script anti-spam Halley;
tutti e 52 i siti con quella firma condividono lo stesso schema URL Halley.
Punto aperto chiuso.

### ⚠️ La conclusione della v1 era falsa

La v1 affermava: *"il modello AGID standardizza i tracciati URL, quindi basta uno
scraper"*. **Non è vero.** `bootstrap-italia` (presente su 107/125) è il kit UI di
Designers Italia: misura l'**aspetto**, non l'architettura dei contenuti. I
tracciati divergono per fornitore:

| | Halley | WP-AGID | Municipium |
|---|---|---|---|
| notizie | `/novita/notizie/novita_31.html` (underscore, ID statici) | `/novita/notizie/` + slug | `/it/news/<slug>` |
| eventi | dentro `/vivere_il_comune/` | `/vivere-il-comune/eventi/` | `/it/events` |
| trasparenza | rinvio a `halleyweb.com/.../zf/index.php` | `/amministrazione/documenti-e-dati/` | rinvio a `hypersicapp.net/*.aspx` |

**E il punto che pesa di più:** albo pretorio e amministrazione trasparente — la
materia prima del progetto — vivono in gran parte su **domini terzi del fornitore**
(`halleyweb.com/zf/`, `hypersicapp.net/*.aspx`, `cloud.urbi.it/*.sto`), fuori dal
sito AGID. Lo scraper "unico per il modello AGID" non esiste.

**Conclusione corretta:** servono **2-3 scraper per famiglia di fornitore**. Il
piano resta fattibile, ma per la ragione opposta a quella scritta nella v1: non
perché AGID uniforma, ma perché **la concentrazione dei fornitori è altissima** e
dentro ogni famiglia l'omogeneità è totale (52/52 siti Halley, stesso schema).

### Punti aperti

- **Campobasso** (capoluogo, pesa quanto decine di comuni) risponde con 180 byte:
  sito JS o protetto. Da gestire a mano.
- **11 comuni irraggiungibili** da ritentare.
- **Test end-to-end su 5 comuni** (Halley, WP-AGID, Municipium, fuori standard,
  Campobasso): da homepage a bando estratto con scadenza corretta. È l'esperimento
  che valida o falsifica l'assunzione portante. **Da fare prima di scrivere il resto.**

Dati grezzi: `data/comuni_molise.tsv`.

---

## 4. Pipeline di ingestione

Principio: **il lavoro costoso va fatto sul meno materiale possibile.**

| # | Stadio | Cosa fa |
|---|---|---|
| 1 | **Discover** | Interroga gli endpoint per famiglia di fornitore (inclusi i domini terzi). Notturno. |
| 2 | **Fetch + dedup** | Solo il nuovo. Hash del contenuto come chiave. |
| 3 | **Normalize** | PDF → testo, con OCR dove serve (Sez. 5). |
| 4 | **Triage** | Classifica *prima* di spendere. Regole + modello piccolo. |
| 5 | **Extract** | Structured output contro schema JSON per tipo. Mai testo libero: sempre campi. |
| 6 | **Resolve** | Entity resolution *gazetteer-first*. |
| 7 | **Store** | Postgres, provenance obbligatoria. |
| 8 | **Review gate** | Sopra soglia si pubblica; sotto, coda di revisione umana ordinata per priorità. |

**6 — Entity resolution.** Il pezzo che tutti sottovalutano. Vantaggio decisivo:
**l'universo è chiuso e noto** — 136 comuni con codice ISTAT, elenco finito di
frazioni e contrade. Dizionario + fuzzy match, deterministico e gratuito; LLM solo
sugli ambigui residui. **È l'investimento con più ritorno del progetto.**

**7 — Provenance.** Ogni fatto porta: URL sorgente, hash documento, data di
estrazione, versione estrattore, confidenza. **Nessun fatto pubblicato senza link
al documento originale.** È la differenza fra "il sito dice" e "l'atto dice, eccolo".

**8 — Review gate, ordinato per priorità.** La coda si ordina per
**danno se sbagliata × probabilità che sia sbagliata**. Una scadenza di bando a
bassa confidenza va in cima. Questo ranking ottimizza la risorsa più scarsa del
progetto — il tempo umano — e ha un segnale vero fin dal giorno uno.

*Nota sul carico:* stima ~7-10.000 estrazioni/anno, ~15% sotto soglia →
**3-4 revisioni al giorno**, non decine. Sostenibile, soprattutto ristretto ai bandi.

### Cosa NON costruire

Un **algoritmo di ranking delle news**. Non ci sono news: ci sono fatti con una
scadenza, il cui ordinamento è deterministico. Un ranking richiede un segnale da
ottimizzare, e senza utenti si tarano pesi contro il nulla. Peggio: ordinare per
"interesse" reintroduce giudizio editoriale opaco — se declassi un bando e qualcuno
perde la scadenza, è colpa tua. **Al suo posto:** punteggio di salienza a regole e
spiegabile (prossimità scadenza, match geografico, match categoria, importo),
dichiarabile in chiaro all'utente. La spiegabilità è essa stessa un asset di
reputazione. Il ranking personalizzato diventa sensato quando la newsletter avrà
aperture e click da cui imparare.

---

## 5. OCR — decisione rimandata al benchmark

Campione di 20 PDF: 10 nativi, 6 scansioni, 4 "misti".

⚠️ **Campione inutilizzabile per decidere.** 3 dei 4 "misti" sono lo stesso
contenuto — pagine web salvate come PDF dal server di Castropignano, cioè fetch
falliti. I misti veri sono ~6%, non 20%. Con n=18 l'intervallo di confidenza sulle
scansioni è **16-56%**. E il campione viene dalle homepage, distorto verso il
meglio (brochure, relazioni: roba nata digitale). L'albo pretorio starà peggio.

**DECISIONE PRESA (benchmark eseguito — vedi `spike/RISULTATI-OCR.md`).**
Su 82 documenti reali di albo e bandi, da 5 comuni e 2 fornitori:
**87% testo nativo, 13% scansioni** (IC 95%: 7,2–22,3%), mediana 3 pagine.
Il 30% del primo campione era un artefatto: quei PDF venivano dalle homepage
(brochure e relazioni), non dagli atti. **Con il 13%, Tesseract locale basta** e
l'OCR esce dalla lista dei costi rilevanti. Niente vision LLM a consumo.

⚠️ **Nuova famiglia di fonti non prevista: le piattaforme di e-procurement.**
Fra i link dei bandi compaiono sistemi terzi (`traspare.com` e simili). Dal 2024
le gare sopra soglia sono obbligatoriamente digitalizzate su queste piattaforme:
il sito del comune resta l'indice, il contenuto vive altrove. **Censita (vedi `spike/RISULTATI-EPROCUREMENT.md`): Traspare, 10+ comuni molisani,
HTML server-rendered, istanze per Centrale Unica di Committenza (un adattatore
copre più comuni).**

⚠️ **Verificato che ANAC NON è una scorciatoia.** Il portale open data ANAC
(CKAN con API, OCDS 1.1, CC-BY-SA) contiene **solo dati post-aggiudicazione** —
400 record su 400 hanno `awards`, zero bandi aperti — ed è **fermo all'8 aprile**.
Ottimo per un prodotto di *analisi storica* ("chi vince gli appalti in Molise"),
inutile per le scadenze aperte. Nessuna fonte nazionale sostituisce gli
adattatori per fornitore.

~~L'OCR entra come **interfaccia astratta**.~~ La scelta fra
Tesseract locale, vision LLM o ibrido si prende dopo un benchmark su **50-100
documenti veri di albo pretorio**. Nessuna spesa prima di quel dato.

**Costi:** vedi **Sez. 5-bis** per i volumi misurati. Le stime economiche della v1 ("~5 documenti utili/settimana per comune",
"spesa LLM trascurabile") erano inventate e sono **ritirate**. La maggioranza dei
136 comuni ha meno di 1.000 abitanti; Campobasso è un multiplo. Le conclusioni
economiche si traggono dallo stesso benchmark.

---

---

## 5-bis. Volumi MISURATI e la via maestra CSV

*(aggiunto dopo gli spike sugli adattatori — sostituisce le stime inventate)*

### Halley espone un export CSV nativo

`<base>/atti-amministrativi/{determine|delibere}/csv?anno=<YYYY>&ricerca=1`

Restituisce metadati **già strutturati**, in ISO-8859-1:

```
"Unità organizzativa";"Registro generale";"Numero particolare";Data;Oggetto;
"Data inizio pubblicazione";"Data fine pubblicazione";"Data esecutiva";Ufficio;Dirigente
```

**Conseguenze, tutte a favore:**

- Per gli atti Halley **non serve scraping HTML** né LLM per i metadati.
- Il campo `Oggetto` basta al **triage** (stadio 4): si decide cosa vale la pena
  aprire leggendo una stringa, senza scaricare un solo PDF.
- `Data fine pubblicazione` è **il termine legale dell'albo** → si aggancia
  direttamente alla regola GDPR della Sez. 7: dopo quella data il documento non
  va più linkato come vivo.
- Esiste anche il filtro `dataDal`/`dataAl` sull'elenco → si scarica il **flusso
  corrente**, non l'archivio.

Verificato su 3 comuni Halley `zf` su 3.

### URBI: export NON disponibile (verificato)

Cercato e **non trovato**: nessun endpoint CSV/JSON/XML nel portale URBI.
Le occorrenze di `csv`/`json`/`xml` nelle pagine sono rumore CSS
(`data:image/svg+xml`); le 59 occorrenze di `OpenData` sono solo una convenzione
di naming dentro gli URL di download (`SottoContesto=OpenData`), non un feed.
Provato anche `StwEvent=910001` su `ur1UR037.sto`: risposta vuota.

**Conclusione: i due fornitori non sono simmetrici.**

| | Halley | URBI |
|---|---|---|
| Metadati atti | **CSV nativo, ricco** | scraping HTML |
| Export per categoria | CSV (indice file + date modifica) | assente |
| Costo di ingestione metadati | ~zero | adattatore da mantenere |

L'adattatore URBI funziona (Sez. spike), quindi non è un problema — ma **URBI
costa di più da mantenere** e va messo in conto: se il portale cambia, si rompe,
mentre il CSV Halley è un contratto più stabile.

### L.190/2012 — pista battuta, resa modesta

Entrambi i fornitori espongono la sezione *"Informazioni sulle singole procedure
in formato tabellare"* (art. 1 c. 32 L.190/2012, delib. ANAC 39/2016), che è
**obbligatoria per legge e quindi indipendente dal fornitore**.

Halley la esporta via `/trasparenza/index/esporta-csv/categoria/<N>` — un export
**generico per categoria di Amministrazione Trasparente**. Ma restituisce
l'*indice dei file pubblicati* (Descrizione, Peso, Data inserimento, Data ultima
modifica), non il contenuto delle procedure.

**Vale comunque, per due usi:**
- **rilevamento delle modifiche**: `Data ultima modifica` dice cosa è cambiato
  senza riscaricare nulla — ottimo per lo stadio 2 (fetch + dedup);
- **mappa di copertura**: dice quali categorie un comune popola davvero e quali
  lascia vuote.

### Volumi reali (atti 2026, gen–ago)

| Comune | Abitanti ca. | Determine | Delibere | Totale |
|---|---|---|---|---|
| Campomarino | ~8.000 | 587 | 160 | 747 |
| Cercemaggiore | ~3.700 | 463 | 99 | 562 |
| Baranello | ~2.700 | 326 | 120 | 446 |

Media ≈ 585 atti in 8 mesi → **~880 atti/anno per comune**.
Proiezione sui 136 comuni: **~120.000 atti/anno**.

⚠️ È **3,4× la stima della v1** (35.000/anno), che era inventata. E non include
l'archivio storico: il solo Cercemaggiore ha 758 pagine di determine
(~7.580 atti) accumulate.

### Conseguenze sul piano

1. **Il triage non è un'ottimizzazione: è la precondizione.** Senza, il sistema
   annega prima di produrre valore. Ma con il CSV il triage costa quasi nulla,
   perché gira su una stringa di testo già pronta.
2. **Partire dal flusso corrente** (ultimi N mesi via `dataDal`). Lo storico è un
   progetto separato, da fare solo se serve davvero.
3. **Le stime di costo LLM restano basse** proprio grazie al CSV: si apre un PDF
   solo dopo che il triage ha detto sì.
4. **L'OCR resta il costo dominante** e per Halley diventa **vincolante**: la
   scadenza dei bandi non è nei campi strutturati, sta solo dentro il PDF.

---

## 6. Distribuzione — la sezione che mancava

"Riferimento" è uno status **sociale**, non tecnico: esiste solo quando altre
persone lo usano e lo citano. La v1 non dedicava una riga a come qualcuno scopre
il prodotto. **Un database perfetto che nessuno usa non è un riferimento.**

⚠️ Peggio: le ragioni che scartano la testata AI **tagliano anche il canale
organico**. Migliaia di pagine-entità generate automaticamente sono lo stesso
pattern che Google punisce, o restano pagine sottili che non rankano. E gli answer
engine ingeriscono dati CC-BY rispondendo senza mandare visitatori. Senza un
canale proprio, il design ottimizza per essere **la fonte invisibile dietro la
risposta di qualcun altro**.

### Il canale: newsletter curata a basso volume

*"I bandi in scadenza nei tuoi comuni"* — settimanale, più un canale
WhatsApp/Telegram.

Gli argomenti anti-testata **non le si applicano**: un'email a settimana non è
scaled content; riassumere atti pubblici non è l'art. 15; il posizionamento non è
cronaca. Scartando la testata, la v1 aveva buttato via anche l'unica cosa che
della testata serviva: **l'audience**.

### Dati aperti — con una precisazione

API pubblica e dataset scaricabili restano, ma **dopo** che esiste qualcosa che
qualcuno vuole citare, e **solo sui fatti estratti** (vedi Sez. 7). Il flywheel
"chi usa i dati ti cita" presuppone il problema già risolto: per citarti devono
prima trovarti. Vale inoltre riconoscere il limite: la citazione formale costruisce
autorità presso giornalisti, ricercatori e PA — non presso i 290.000 molisani.
Quella la costruisce il canale diretto.

---

## 7. GDPR — la sezione che mancava

Gli atti comunali sono pieni di dati personali: beneficiari di contributi,
dipendenti, contenziosi, condizioni economiche.

⚠️ **Il punto specifico e dirimente:** gli atti dell'albo pretorio hanno un
**termine legale di pubblicazione** (tipicamente 15 giorni), e il Garante ha già
sanzionato comuni per averli lasciati indicizzabili oltre i termini. Una pipeline
che archivia e ripubblica quegli atti a tempo indefinito, con API aperta e licenza
CC-BY, farebbe sistematicamente — da privato, senza base giuridica di interesse
pubblico — ciò che al comune stesso è vietato. CC-BY su dataset con dati personali
è di per sé incoerente: non si può licenziare liberamente ciò che non si può
trattare liberamente.

### Regole, a livello di schema, da subito

1. **Si pubblicano i fatti estratti** (bando, scadenza, importo, ente, requisiti).
2. **Non si ripubblicano mai i documenti grezzi.** Si linkano alla fonte finché è viva.
3. **Nomi di persone fisiche fuori dai campi estratti di default.** Eccezione:
   titolari di cariche pubbliche nell'esercizio delle funzioni, con cautela.
4. Da produrre: base giuridica, DPIA, policy di minimizzazione, procedura per il
   diritto all'oblio (strutturalmente difficile con provenance immutabile e
   dataset scaricabili — ragione in più per la regola 2).
5. **ToS/disclaimer:** dichiarare esplicitamente che **fa fede l'atto originale**.
   Due righe che valgono una causa.

Presa ora, questa scelta costa un paragrafo. Presa dopo, costa una migrazione e
forse una sanzione.

---

## 8. Decadimento e abbandono — la sezione che mancava

Il progetto dipende da una persona sola, in perpetuo, sopra un lavoro esistente.
Un riferimento **stantio è peggio di nessun riferimento**: pubblica scadenze
sbagliate con autorevolezza. Va progettato il degrado, non solo il funzionamento.

- **TTL su ogni fatto.** Bando oltre la scadenza → auto-archiviato. Evento passato
  → sparisce. Dato non riverificato da N giorni → marcato "non verificato di recente".
- **Kill switch.** Se il review gate accumula arretrato oltre soglia, la
  pubblicazione di contenuti nuovi si ferma da sola.
- **La soglia di auto-pubblicazione si tara sul tempo umano disponibile**, non viceversa.

Così l'abbandono degrada il sito invece di avvelenarlo.

---

## 9. Rapporto con gli enti

**Due fornitori controllano la maggioranza dei siti.** Un blocco IP o una regola
WAF a livello di piattaforma spegne metà del progetto in un giorno. (Precedente
noto nel workspace: IP bandito da un hosting per polling curl.)

- User-agent identificabile, con pagina che spiega chi sei e perché.
- Rate limit conservativi; rispetto di robots.txt.
- **Trasformare la vulnerabilità in leva:** contatto diretto con Halley e con i
  gestori WP-AGID. Un feed concordato vale più di tre scraper.

---

## 10. Scope di lancio

**"Tutti i bandi aperti del Molise, per comune, con scadenza verificata e link
all'atto" + newsletter settimanale.**

Perché i bandi e non gli eventi (che la v1 ipotizzava):

- I bandi **vivono esattamente dove la pipeline legge**. Le sagre molisane no:
  nascono su Facebook e sulle pagine Pro Loco. Lo scraper catturerebbe una frazione
  minoritaria degli eventi reali, e un calendario incompleto perde contro portali
  mediocri ma alimentati a mano.
- I bandi **non hanno concorrenti strutturati**. Gli eventi ne hanno quattro
  (visitmolise.eu, Moliseinvita, EventiMolise, Passaporto del Molise) — e la loro
  esistenza suggerisce che lì il problema non sia la qualità del dato.
- Gli utenti dei bandi hanno un bisogno **acuto e ricorrente**.

**Ridurre anche la copertura iniziale:** 30-40 comuni sulle due famiglie maggiori
+ Campobasso a mano, non 136.

> Un sito che copre perfettamente una cosa che nessun altro copre è un riferimento
> dal giorno uno. Otto entità coperte all'86% da una persona sola non lo saranno mai.

---

## 11. Da decidere

- [ ] **Test end-to-end su 5 comuni** (Sez. 3) — prerequisito a tutto il resto
- [ ] **Benchmark OCR** su 50-100 documenti d'albo (Sez. 5) + stime di costo vere
- [ ] Gestione errori e osservabilità: comune che cambia sito, PDF illeggibile,
      estrazione che contraddice un dato esistente
- [ ] Strategia di test: come verificare l'accuratezza dell'estrazione su scala
- [ ] **Dove gira la pipeline.** Se è il Mac M1 8GB, è un single point of failure
      non dichiarato; se è cloud, è un costo non stimato. Nota: GitHub Actions
      risulta bloccato per budget in questo workspace.
- [ ] **Fonti già strutturate ignorate dal censimento:** dati.gov.it, OpenCoesione,
      ANAC, dataset ISTAT. Parte di ciò che si vuole scrapare esiste già pronto.
- [ ] Strategia per Campobasso (sito JS/protetto)
- [ ] **Domanda ancora aperta all'utente:** cosa cerca un molisano che non è nella
      tabella della Sez. 2?

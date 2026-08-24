# Adattatore URBI — esito

**Data:** 22 agosto 2026 · Script: `urbi_adapter.py` · Costo: zero (nessun LLM)

## Verdetto: FUNZIONA, e si replica

Catena completa validata su **5 comuni URBI**: homepage → albero di
Amministrazione Trasparente → foglia dei bandi → PDF → testo → **scadenza**.

| Comune | Hosting | DB_NAME | Nodi | Documenti |
|---|---|---|---|---|
| Casacalenda | servizionline dedicato | `n1200318` | 90 | **78** |
| Colliavolturno | servizionline dedicato | `n201351` | 93 | **37** |
| Acquaviva d'Isernia | servizionline dedicato | `wt00034640` | 94 | 3 |
| Casalciprano | servizionline dedicato | `n201815` | 88 | 1 |
| Campolieto | `cloud.urbi.it` | `n201798` | 86 | 0 (sezioni vuote) |

Estrazione della scadenza verificata su un bando reale di Casacalenda:

> `15.06.2025` — spia: *"entro e non oltre le"*
> «…deve essere presentata unicamente per via telematica **entro e non oltre le
> ore 23:59 del 15.06.2025**, mediante la compilazione del format…»

## Il modello di navigazione URBI

```
homepage comune
  └─ scopre host + DB_NAME (identificatore dell'ente)
     └─ ur1UR033.sto?DB_NAME=…            albero Amministrazione Trasparente
        └─ ur1UR033.sto?…&NodoSel=<N>     foglia: tabella dei documenti
           └─ fecore01.sto?…&FNFH=x.pdf   download del file
```

## Le tre trappole che facevano fallire lo scraping generico

1. **Il link di download non è un `<a href>`.** Sta in
   `data-w3cbt-button-onclick-params` su un `<button>`. Un crawler che cerca
   `href` con `.pdf` non trova **nulla** — ed è esattamente ciò che era successo
   nello spike sui 5 comuni.
2. **Il markup usa `<a href ='…'>`** — spazio prima dell'uguale e **apici
   singoli**. Un regex che assume `href="` restituisce zero match su una pagina
   che contiene 92 nodi.
3. **Due varianti di hosting e due formati di DB_NAME.**
   `servizionline.<comune>.it` oppure `cloud.urbi.it` multi-tenant; e il DB_NAME
   non è sempre `n<cifre>` — esiste anche `wt<cifre>`. Assumere una sola forma
   fa fallire il 40% dei comuni in fase di scoperta.

## Il risultato che conta di più

**I NodoSel sono STABILI tra comuni diversi:**

| NodoSel | Sezione |
|---|---|
| 23 | Bandi di concorso |
| 45 | Sovvenzioni, contributi, sussidi, vantaggi economici |
| 109 | Bandi di gara in corso |
| 110 | Bandi di gara scaduti ed esiti (`ur1UR037`) |

La tassonomia di Amministrazione Trasparente è **fissata per legge**
(D.Lgs 33/2013), quindi identica in ogni installazione URBI. Non va scoperta
comune per comune: si punta dritti al nodo.

**Conseguenza:** l'adattatore si replica sugli altri comuni URBI a costo
marginale ~zero. L'unica cosa che cambia per ente è host + DB_NAME, e quelli si
scoprono dalla homepage automaticamente.

## Cosa resta da fare su URBI

- **Paginazione:** le foglie con molti documenti sono probabilmente paginate.
  Casacalenda ne dà 78 in una schermata: verificare se è tutto o se c'è un
  "pagina successiva".
- **Un documento su ~60 dà HTTPError** (nome file vuoto): gestire, non è bloccante.
- **Sezioni vuote sono normali**, non un errore: Campolieto non ha bandi aperti.
  Il sistema deve distinguere "vuoto" da "fallito" — altrimenti il monitoraggio
  urla a vuoto.
- **Deduplica:** lo stesso bando appare in più sezioni.

## Cosa questo dice del piano generale

La stima "giorni per adattatore" è **confermata** — questo è costato una
sessione, incluse le tre trappole. Ma la parte replicabile è molto più grande
del previsto: **un adattatore per fornitore copre tutti i suoi comuni**, perché
la struttura è imposta dalla normativa, non dal singolo ente.

Prossimo bersaglio per copertura: **Halley** (23 comuni rilevati + ~40 probabili).

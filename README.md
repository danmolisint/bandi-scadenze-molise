# Bandi e scadenze Molise

Raccoglie dagli albi pretori e dai siti dei **136 comuni del Molise** i bandi,
gli avvisi e i contributi con scadenza aperta — trasporto scolastico, mense,
borse di studio, rimborsi, sostegno alle famiglie — e li segnala prima che
scadano.

📱 **Canale WhatsApp:** <https://whatsapp.com/channel/0029Vb99S1l9MF98stPcAd1C>

Servizio **indipendente e non ufficiale**. Fa fede sempre l'atto originale
pubblicato dal Comune, linkato in ogni voce.

## Com'è fatto

```
comuni  →  adattatore per fornitore  →  triage  →  estrazione  →  classificatore  →  gate  →  messaggio
```

**Sei adattatori**, perché i comuni italiani usano una manciata di piattaforme:

| Adattatore | Cosa legge |
|---|---|
| `halley_adapter` | portale Halley `zf` — ha un export CSV nativo |
| `halley_eg_adapter` | secondo prodotto Halley, `EG0/*.HBL` |
| `urbi_adapter` | portale URBI (PA Digitale), solo scraping |
| `municipium_adapter` | Municipium — unica vera API pubblica |
| `novita_adapter` | le *Novità* sui siti comunali: il flusso corrente |
| `sitemap_adapter` | comuni con modello AGID e sitemap |

**Il classificatore** distingue un *termine per presentare domanda* da una
scadenza qualsiasi (validità di un DURC, fine lavori, durata di una borsa).
È a regole, senza LLM: la precisione passa dal 9% a circa il 100%.
Il segnale decisivo è l'**orario** — «entro le ore 13:00 del giorno» è una
domanda, una validità non ha mai un orario.

## Privacy

Il database **non è in questo repository**. Gli oggetti degli atti contengono
nomi di persone fisiche: pubblicarli violerebbe i limiti di pubblicazione degli
albi pretori. Si pubblicano i **fatti estratti**, mai i documenti grezzi.

## Uso

```bash
python3 pipeline/rileva_tutti.py       # quale piattaforma usa ogni comune
python3 pipeline/ingest.py --tutti     # ingestione
python3 pipeline/collega_atti.py       # dagli atti ai documenti di gara
python3 pipeline/messaggio.py          # messaggio settimanale
python3 pipeline/sito.py               # pagina pubblica
```

Licenza dei dati estratti: CC-BY. Codice: MIT.

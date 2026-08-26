#!/usr/bin/env python3
"""
Genera la pagina pubblica: un file HTML statico, dalla stessa vista che alimenta
il messaggio.

Scelte, e perche':
  * **Una pagina sola.** Non un portale: l'elenco delle scadenze aperte e un
    filtro. Tutto il resto e' lavoro che non serve a nessuno finche' non c'e'
    un lettore.
  * **Statica.** Nessun server, nessun database esposto, nessuna superficie di
    attacco. Si rigenera con il ciclo quotidiano e si pubblica ovunque.
  * **Sobria.** Il pubblico e' fatto di cittadini, comuni e giornalisti: la
    credibilita' vale piu' dell'effetto. Un servizio pubblico non deve sembrare
    una startup.
  * **Ogni voce porta l'atto.** Non affermiamo: indichiamo la fonte.

Uso: python3 pipeline/sito.py [--giorni N]
"""
import sys, re, html, sqlite3, pathlib, datetime

RADICE = pathlib.Path(__file__).resolve().parent.parent
CANALE = "https://whatsapp.com/channel/0029Vb99S1l9MF98stPcAd1C"
sys.path.insert(0, str(RADICE / "pipeline"))
from messaggio import pulisci, data_lunga, MESI

CSS = """
:root{
  --sfondo:#fbfaf8; --carta:#fff; --testo:#1b1a18; --tenue:#6b6660;
  --bordo:#e6e2dc; --accento:#7a5c3e;
  --urgente:#a3341f; --vicino:#a86a15; --calmo:#3f6b46;
}
@media (prefers-color-scheme: dark){
  :root{ --sfondo:#141412; --carta:#1d1c1a; --testo:#eceae6; --tenue:#a09a92;
         --bordo:#2e2c29; --accento:#c9a37a;
         --urgente:#e0765f; --vicino:#dfae5c; --calmo:#7fb489; }
}
*{box-sizing:border-box}
body{margin:0;background:var(--sfondo);color:var(--testo);
  font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
.involucro{max-width:820px;margin:0 auto;padding:2.5rem 1.25rem 4rem}
header{border-bottom:2px solid var(--bordo);padding-bottom:1.5rem;margin-bottom:1.75rem}
h1{font-size:1.75rem;line-height:1.2;margin:0 0 .4rem;letter-spacing:-.015em}
.sottotitolo{color:var(--tenue);margin:0;font-size:.95rem}
.cerca{width:100%;padding:.7rem .9rem;margin:1.5rem 0 .5rem;font-size:1rem;
  border:1px solid var(--bordo);border-radius:8px;background:var(--carta);color:var(--testo)}
.cerca:focus{outline:2px solid var(--accento);outline-offset:1px}
.conteggio{color:var(--tenue);font-size:.87rem;margin:0 0 1.5rem}
.voce{background:var(--carta);border:1px solid var(--bordo);border-radius:10px;
  padding:1.1rem 1.2rem;margin-bottom:.85rem}
.riga1{display:flex;flex-wrap:wrap;gap:.6rem;align-items:baseline;margin-bottom:.4rem}
.comune{font-weight:650;font-size:1.05rem}
.scadenza{font-size:.87rem;font-weight:600;padding:.15rem .5rem;border-radius:99px;
  border:1px solid currentColor}
.u-urgente{color:var(--urgente)} .u-vicino{color:var(--vicino)} .u-calmo{color:var(--calmo)}
.oggetto{margin:.15rem 0 .7rem}
.fonte{font-size:.85rem}
.fonte a{color:var(--accento);text-decoration:none;border-bottom:1px solid transparent}
.fonte a:hover,.fonte a:focus{border-bottom-color:var(--accento)}
.vuoto{color:var(--tenue);padding:2rem 0;text-align:center}
.canale{display:inline-block;margin:0 0 1.75rem;padding:.6rem 1.1rem;
  border:1px solid var(--accento);border-radius:99px;color:var(--accento);
  text-decoration:none;font-size:.92rem;font-weight:600}
.canale:hover,.canale:focus{background:var(--accento);color:var(--sfondo)}
footer{margin-top:2.5rem;padding-top:1.5rem;border-top:1px solid var(--bordo);
  color:var(--tenue);font-size:.85rem}
footer p{margin:.5rem 0}
.avvertenza{background:var(--carta);border-left:3px solid var(--vicino);
  padding:.9rem 1.1rem;border-radius:0 8px 8px 0;margin:1.5rem 0;
  font-size:.88rem;color:var(--tenue)}
.avvertenza p{margin:.45rem 0}
.avvertenza strong{color:var(--testo)}
@media (max-width:520px){ .involucro{padding:1.75rem 1rem 3rem} h1{font-size:1.45rem} }
"""

JS = """
const campo=document.getElementById('cerca');
const voci=[...document.querySelectorAll('.voce')];
const conteggio=document.getElementById('conteggio');
const vuoto=document.getElementById('vuoto');
function filtra(){
  const q=campo.value.trim().toLowerCase();
  let n=0;
  voci.forEach(v=>{
    const ok=!q||v.dataset.cerca.includes(q);
    v.hidden=!ok; if(ok)n++;
  });
  conteggio.textContent=n===1?'1 scadenza aperta':n+' scadenze aperte';
  vuoto.hidden=n>0;
}
campo.addEventListener('input',filtra);
"""


def genera(giorni=90):
    cx = sqlite3.connect(RADICE / "data" / "molise.db")
    oggi = datetime.date.today()
    righe = cx.execute("""SELECT comune, scadenza, titolo, fonte_url
                          FROM bandi_aperti WHERE scadenza <= date('now', ?)
                          ORDER BY scadenza, comune""", (f"+{giorni} day",)).fetchall()
    # una riga per (comune, scadenza): stessa misura, fonti diverse
    migliori = {}
    for r in righe:
        k = (r[0], r[1])
        pref = (0 if ("attachment.php" in (r[3] or "") or "fecore" in (r[3] or "")) else 1)
        if k not in migliori or pref > migliori[k][0]:
            migliori[k] = (pref, r)
    righe = [v[1] for v in sorted(migliori.values(), key=lambda x: (x[1][1], x[1][0]))]

    comuni = cx.execute("""SELECT count(DISTINCT comune_istat) FROM fonte
                           WHERE attiva=1 AND ultimo_esito IN ('ok','vuoto')""").fetchone()[0]
    e = html.escape

    voci = []
    for comune, scad, titolo, url in righe:
        gg = (datetime.date.fromisoformat(scad) - oggi).days
        classe = "u-urgente" if gg <= 7 else ("u-vicino" if gg <= 20 else "u-calmo")
        etichetta = "scade oggi" if gg == 0 else (f"scade domani" if gg == 1
                    else f"{gg} giorni")
        oggetto = pulisci(titolo)
        cerca = e(f"{comune} {oggetto}".lower())
        voci.append(f"""    <article class="voce" data-cerca="{cerca}">
      <div class="riga1">
        <span class="comune">{e(comune)}</span>
        <span class="scadenza {classe}">{e(data_lunga(scad))} · {e(etichetta)}</span>
      </div>
      <p class="oggetto">{e(oggetto)}</p>
      <p class="fonte"><a href="{e(url)}" rel="noopener nofollow">Leggi l'atto originale →</a></p>
    </article>""")

    pagina = f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Scadenze aperte nei comuni del Molise</title>
<meta name="description" content="Bandi, avvisi e contributi con scadenza aperta nei comuni molisani, raccolti dagli albi pretori e dai siti comunali.">
<style>{CSS}</style>
</head>
<body>
<div class="involucro">
<header>
  <h1>Scadenze aperte nei comuni del Molise</h1>
  <p class="sottotitolo">Bandi, avvisi e contributi ancora aperti, raccolti dai
  siti e dagli albi pretori di {comuni} comuni.</p>
</header>

<label for="cerca" class="visually-hidden" style="position:absolute;left:-9999px">Cerca per comune o argomento</label>
<input id="cerca" class="cerca" type="search" placeholder="Cerca il tuo comune…" autocomplete="off">
<p id="conteggio" class="conteggio">{len(righe)} scadenze aperte</p>

<a class="canale" href="{e(CANALE)}" rel="noopener">
  Ricevile ogni lunedì su WhatsApp →
</a>

{chr(10).join(voci)}

<p id="vuoto" class="vuoto" hidden>Nessuna scadenza corrisponde alla ricerca.</p>

<div class="avvertenza">
  <p><strong>Servizio indipendente e non ufficiale.</strong> Non è gestito né
  approvato da alcun Comune, dalla Regione Molise o da altro ente pubblico.</p>
  <p>Le informazioni sono raccolte ed elaborate con strumenti automatici a partire
  da documenti pubblici. Date e contenuti possono essere incompleti, imprecisi o
  non aggiornati. <strong>Fa fede esclusivamente l'atto originale</strong>
  pubblicato dal Comune, linkato in ogni voce: verificalo sempre prima di
  presentare una domanda.</p>
  <p>L'assenza di un avviso da questa pagina non significa che non esista: non
  tutti i comuni sono monitorati e non tutti i documenti sono leggibili
  automaticamente.</p>
  <p>Chi gestisce questa pagina non risponde di errori, omissioni o ritardi, né
  delle conseguenze derivanti dall'uso delle informazioni.</p>
</div>

<footer>
  <p>Aggiornato il {oggi.day} {MESI[oggi.month-1]} {oggi.year}.</p>
  <p>I dati provengono dagli albi pretori e dai siti istituzionali dei comuni
  molisani, tutti documenti pubblici. Questa pagina non sostituisce le fonti
  ufficiali: le rende trovabili.</p>
  <p>Le informazioni sono estratte da documenti pubblici con software automatico
  a regole deterministiche, <strong>non</strong> con sistemi di intelligenza
  artificiale. Se in futuro verranno impiegati sistemi di IA, sarà indicato qui.</p>
  <p>Canale WhatsApp: <a href="{e(CANALE)}" rel="noopener">Bandi e scadenze Molise</a><br>
  Segnalazioni e correzioni: <a href="mailto:daniel.molisnt@hotmail.com">daniel.molisnt@hotmail.com</a></p>
</footer>
</div>
<script>{JS}</script>
</body>
</html>"""

    f = RADICE / "sito" / "index.html"
    f.write_text(pagina)
    return f, len(righe)


if __name__ == "__main__":
    g = int(sys.argv[sys.argv.index("--giorni") + 1]) if "--giorni" in sys.argv else 90
    f, n = genera(g)
    print(f"generato {f}  —  {n} voci, {f.stat().st_size // 1024} KB")

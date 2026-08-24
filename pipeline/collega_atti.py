#!/usr/bin/env python3
"""
Salto atto -> documento di gara.

Il problema che risolve: il CSV Halley da' i metadati degli atti ("determina 238
approva una procedura di gara") ma non un file da aprire, quindi si sa CHE un
bando esiste e non QUANDO scade. Il salto mancante e':

  elenco atti filtrato per data      ?ricerca=1&dataDal=..&dataAl=..
    -> /atti-amministrativi/<tipo>/dettaglio/atto/<token>
       -> /de/attachment.php?serialDocumento=<id>&p7m=1&mosdoc=0
          -> PDF -> scadenza

⚠️ TRAPPOLA: `p7m=1` restituisce il **PDF**; SENZA il parametro si ottiene il
contenitore firmato PKCS#7 (`.p7m`), che non e' un PDF e non si legge. Il nome
del parametro dice l'opposto di cio' che fa.

Si parte dalla finestra recente, non dall'archivio: un bando scaduto non serve.

Uso:
    python3 pipeline/collega_atti.py [--giorni N] [--comuni N]
"""
import re, sys, html, json, time, pathlib, urllib.request, urllib.error, datetime

RADICE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "spike"))
sys.path.insert(0, str(RADICE / "pipeline"))
from store import Store, sha
from ingest import triage, data_iso, estrai_e_salva, registra_contenuto, _classifica

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
PAUSA = 1.0
TIPI = ("determine", "delibere")


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=45) as r:
        raw, hdr = r.read(), dict(r.headers)
    return (raw, hdr) if binary else (raw.decode("iso-8859-1", "replace"), hdr)


def piano(fr):
    fr = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fr, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fr))).strip()


# Il link di dettaglio cambia forma fra la prima pagina e le successive:
#   pagina 1  -> /dettaglio/atto/<token>
#   pagina N  -> /dettaglio/table-<tipo>-public-page/<N>/atto/<token>
# Un regex che copre solo la prima forma legge il 4% del flusso e sembra funzionare.
RX_DETTAGLIO = re.compile(
    r"""href\s*=\s*(["'])([^"']*?/dettaglio/(?:table-[a-z]+-public-page/\d+/)?atto/[A-Za-z0-9\-]+)\1""")
RX_GG = re.compile(r"\b([0-3]\d)/([01]\d)/(20\d\d)\b")


def _righe(P, base):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", P, re.S | re.I):
        m = RX_DETTAGLIO.search(tr)
        if not m:
            continue
        celle = [piano(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
        celle = [c for c in celle if c]
        oggetto = max(celle, key=len) if celle else ""
        data = None
        for c in celle:
            g = RX_GG.search(c)
            if g:
                data = f"{g.group(3)}-{g.group(2)}-{g.group(1)}"
                break
        out.append((oggetto, urllib.parse.urljoin(base + "/", m.group(2)), data))
    return out


def atti_recenti(base, tipo, dal, al, max_pagine=12):
    """Percorre l'elenco (ordinato dal piu' recente) e si ferma quando le date
    escono dalla finestra. Piu' robusto che affidarsi al filtro per data, che
    non e' detto sopravviva alla paginazione."""
    limite = "-".join(reversed(dal.split("/")))     # dd/mm/yyyy -> yyyy-mm-dd
    radice = f"{base}/atti-amministrativi/{tipo}"
    visti, out = set(), []
    for n in range(1, max_pagine + 1):
        u = radice if n == 1 else f"{radice}/table/table-{tipo}-public-page/{n}"
        try:
            pag, _ = get(u)
        except Exception:
            break
        righe = _righe(html.unescape(pag), base)
        if not righe:
            break
        nuove = 0
        for oggetto, url, data in righe:
            if url in visti:
                continue
            visti.add(url); nuove += 1
            if data and data < limite:
                continue
            out.append((oggetto, url))
        date = [d for _o, _u, d in righe if d]
        if not nuove or (date and max(date) < limite):
            break                                   # tutta la pagina e' fuori finestra
        time.sleep(PAUSA)
    return out


def allegati_atto(url_dettaglio):
    """PDF di un atto. Si prende SEMPRE la variante `p7m=1` (e' quella leggibile)."""
    pag, _ = get(url_dettaglio)
    P = html.unescape(pag)
    seriali = set(re.findall(r"attachment\.php\?serialDocumento=([A-Za-z0-9]+)", P))
    radice = url_dettaglio.split("/zf/")[0]
    campi = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", P, re.S | re.I):
        c = [piano(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
        c = [x for x in c if x]
        if len(c) == 2 and len(c[0]) < 44:
            campi[c[0]] = c[1]
    return [f"{radice}/de/attachment.php?serialDocumento={s}&p7m=1&mosdoc=0"
            for s in sorted(seriali)], campi


import urllib.parse


def main():
    giorni = 120
    max_comuni = 999
    if "--giorni" in sys.argv:
        giorni = int(sys.argv[sys.argv.index("--giorni") + 1])
    if "--comuni" in sys.argv:
        max_comuni = int(sys.argv[sys.argv.index("--comuni") + 1])

    oggi = datetime.date.today()
    dal = (oggi - datetime.timedelta(days=giorni)).strftime("%d/%m/%Y")
    al = oggi.strftime("%d/%m/%Y")
    print(f"finestra: {dal} → {al}  ({giorni} giorni)\n" + "=" * 70)

    st = Store()
    fonti = st.q("""SELECT f.id, f.comune_istat, f.base_url, c.nome
                    FROM fonte f JOIN comune c ON c.istat=f.comune_istat
                    WHERE f.adattatore='halley_zf' ORDER BY c.nome""").fetchall()[:max_comuni]
    print(f"{len(fonti)} comuni Halley zf\n")

    tot = {"atti": 0, "candidati": 0, "allegati": 0, "aperti": 0, "fatti": 0, "aperte": 0}
    for fid, istat, base, nome in fonti:
        cand_com = fatti_com = 0
        for tipo in TIPI:
            try:
                righe = atti_recenti(base, tipo, dal, al)
            except Exception:
                continue
            tot["atti"] += len(righe)
            for oggetto, url_det in righe:
                ok, _m = triage(oggetto, "")
                if not ok:
                    continue
                cand_com += 1; tot["candidati"] += 1
                try:
                    allegati, campi = allegati_atto(url_det)
                except Exception:
                    continue
                tot["allegati"] += len(allegati)
                fine = campi.get("Data fine pubblicazione")
                # senza questa, l'anticipo (pubblicazione -> scadenza) e' incalcolabile:
                # e' la metrica che dice se il servizio arriva in tempo o a cose fatte
                inizio = (campi.get("Data inizio pubblicazione")
                          or campi.get("Data") or campi.get("Data delibera"))
                for u in allegati[:4]:
                    did, nuovo = st.documento(
                        fid, istat, u, sezione=f"atto/{tipo}", titolo=oggetto[:300],
                        genere="FILE", nome_file=u.rsplit("=", 1)[0][-24:],
                        pubblicato_il=data_iso(inizio),
                        fine_pubblicazione=data_iso(fine))
                    if not nuovo:
                        continue
                    try:
                        raw, _h = get(u, binary=True)
                    except Exception:
                        continue
                    tot["aperti"] += 1
                    d = _classifica(raw)
                    st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
                         (d["tipo"], d.get("pagine"), len(raw), did))
                    if registra_contenuto(st, did, d.get("testo", "")):
                        continue
                    n = estrai_e_salva(st, did, d.get("testo", ""), "regole/v1-atto")
                    fatti_com += n; tot["fatti"] += n
                    time.sleep(PAUSA)
                time.sleep(PAUSA)
        st.commit()
        if cand_com or fatti_com:
            print(f"   {nome:<24} atti-bando {cand_com:>3}  scadenze {fatti_com:>2}")

    aperte = st.q("SELECT count(*) FROM bandi_aperti").fetchone()[0]
    print("\n" + "=" * 70)
    print(f"atti nella finestra   {tot['atti']:>6}")
    print(f"candidati dopo triage {tot['candidati']:>6}")
    print(f"allegati trovati      {tot['allegati']:>6}")
    print(f"documenti aperti      {tot['aperti']:>6}")
    print(f"scadenze estratte     {tot['fatti']:>6}")
    print(f"\nBANDI APERTI IN VISTA {aperte:>6}")
    for r in st.q("""SELECT comune, scadenza, confidenza, substr(titolo,1,50)
                     FROM bandi_aperti ORDER BY scadenza LIMIT 12""").fetchall():
        print(f"   {r[1]}  {r[0]:<20} conf {r[2]:.2f}  {r[3]}")
    st.commit()


if __name__ == "__main__":
    main()

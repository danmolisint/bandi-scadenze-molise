#!/usr/bin/env python3
"""
Adattatore URBI (PA Digitale) — dal sito del comune al documento con la scadenza.

Modella la navigazione del portale URBI, che NON e' scrapabile come HTML piatto:

  homepage comune
    -> scopre l'host servizionline e il DB_NAME (identificatore dell'ente)
    -> ur1UR033.sto                  = albero di Amministrazione Trasparente
    -> ur1UR033.sto?NodoSel=<N>      = foglia con la tabella dei documenti
    -> fecore01.sto?...&FNFH=x.pdf   = download effettivo del file

Il link di download NON e' in un <a href>: sta in
`data-w3cbt-button-onclick-params` su un <button>. Ecco perche' un crawler
generico non trova nulla.

Uso:
    python3 urbi_adapter.py                      # Casacalenda, bandi di concorso
    python3 urbi_adapter.py <host-comune>        # altro comune URBI
"""
import re, sys, html, json, time, urllib.request, urllib.parse

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 30, 1.5

# nodi che ci interessano, per etichetta
ETICHETTE_BANDI = re.compile(
    r"bandi di gara in corso|bandi di concorso|sovvenzioni|contributi", re.I)

MESI = ("gennaio febbraio marzo aprile maggio giugno luglio agosto "
        "settembre ottobre novembre dicembre").split()
RX_DATA_NUM = re.compile(r"\b([0-3]?\d)[/\-.]([01]?\d)[/\-.](20\d\d)\b")
RX_DATA_TXT = re.compile(r"\b([0-3]?\d)\s+(" + "|".join(MESI) + r")\s+(20\d\d)\b", re.I)
RX_SCADENZA = re.compile(
    r"(scaden\w*|entro\s+(?:e\s+non\s+oltre\s+)?(?:il|le)|termine\s+perentorio|"
    r"termine\s+ultimo|a\s+pena\s+di\s+esclusione)", re.I)


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw, final = r.read(), r.geturl()
    if binary:
        return raw, final
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc), final
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), final


class AdattatoreUrbi:
    def __init__(self, host_comune):
        self.host_comune = host_comune
        self.base = None      # https://servizionline.<comune>/urbi/progs/urp
        self.db = None        # DB_NAME=nXXXXXXX

    # --- 1. scoperta dei parametri dell'ente -----------------------------
    def scopri(self):
        pagina, _ = get(f"https://{self.host_comune}")
        # Due varianti di hosting, entrambe presenti in Molise:
        #   servizionline.<comune>.it   (sottodominio dedicato)
        #   cloud.urbi.it               (multi-tenant)
        # e il DB_NAME non e' sempre `n<cifre>`: esiste anche `wt<cifre>`.
        m = re.search(r"https://([A-Za-z0-9.\-]*urbi[A-Za-z0-9.\-]*|"
                      r"[A-Za-z0-9.\-]*servizionline[A-Za-z0-9.\-]*)"
                      r"/urbi/progs/urp/[A-Za-z0-9_]+\.sto\?DB_NAME=([A-Za-z]{0,3}\d+)",
                      html.unescape(pagina), re.I)
        if not m:
            raise RuntimeError("host servizionline o DB_NAME non trovati in homepage")
        self.base = f"https://{m.group(1)}/urbi/progs/urp"
        self.db = m.group(2)
        return self.base, self.db

    # --- 2. albero di Amministrazione Trasparente ------------------------
    def albero(self):
        pagina, _ = get(f"{self.base}/ur1UR033.sto?DB_NAME={self.db}")
        pagina = html.unescape(pagina)
        nodi = {}
        # NB: il markup URBI usa `<a href ='...'>` — spazio prima dell'uguale
        # e APICI SINGOLI. Un regex che assume href=" non trova nulla.
        for m in re.finditer(
                r'''href\s*=\s*(["'])(.*?(ur1UR\d+)\.sto\?.*?NodoSel=(\d+).*?)\1'''
                r'[^>]*>(.*?)</a>', pagina, re.S | re.I):
            _q, url, prog, nodo, testo = m.groups()
            testo = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", testo)).strip()
            if not testo:
                continue
            nodi.setdefault(testo, {"programma": prog, "nodo": int(nodo),
                                    "url": urllib.parse.urljoin(self.base + "/", url)})
        return nodi

    # --- 3. documenti in una foglia --------------------------------------
    def documenti(self, nodo, programma="ur1UR033"):
        url = f"{self.base}/{programma}.sto?DB_NAME={self.db}&NodoSel={nodo}"
        pagina, _ = get(url)
        docs = []
        for tr in re.findall(r'<tr\s[^>]*data-w3cbt-widget="tablerow".*?</tr>',
                             pagina, re.S | re.I):
            celle = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
            p = re.search(r'data-w3cbt-button-onclick-params="([^"]+)"', tr)
            if not p:
                continue
            params = html.unescape(p.group(1))
            fn = urllib.parse.parse_qs(urllib.parse.urlparse("?" + params.split("?", 1)[-1]).query)
            # ATTENZIONE: i parametri del bottone sono a volte URL ASSOLUTI
            # (cloud.urbi.it, oppure piattaforme terze come traspare.com).
            # Concatenarli alla base produce URL rotti.
            assoluto = params.lower().startswith(("http://", "https://"))
            url = params if assoluto else f"{self.base}/{params}"
            if assoluto and "urbi/progs" not in params:
                genere = "ESTERNO"          # piattaforma di terzi
            elif "fecore" in params.lower():
                genere = "FILE"
            else:
                genere = "SCHEDA"
            docs.append({
                "titolo": celle[0] if celle else "",
                "tipo": celle[1] if len(celle) > 1 else "",
                "file": (fn.get("FNFH") or [""])[0],
                "genere": genere,
                "url": url,
            })
        return docs, url

    # --- 4. testo del documento ------------------------------------------
    @staticmethod
    def testo(url):
        raw, _ = get(url, binary=True)
        if raw[:4] != b"%PDF":
            return {"tipo": "NON-PDF", "byte": len(raw), "testo": ""}
        import fitz
        d = fitz.open(stream=raw, filetype="pdf")
        t = "\n".join(pg.get_text() for pg in d)
        n = len(d); d.close()
        cpp = len(t.strip()) / n if n else 0
        return {"tipo": "TESTO" if cpp > 200 else ("SCANSIONE" if cpp < 50 else "MISTO"),
                "pagine": n, "char_per_pagina": round(cpp), "byte": len(raw), "testo": t}


def trova_scadenze(testo):
    """Ogni data entro 150 caratteri da una parola-spia di scadenza."""
    out = []
    for m in list(RX_DATA_NUM.finditer(testo)) + list(RX_DATA_TXT.finditer(testo)):
        ctx = testo[max(0, m.start() - 150):m.end() + 60]
        s = RX_SCADENZA.search(ctx)
        if s:
            out.append({"data": m.group(0),
                        "spia": s.group(0),
                        "contesto": re.sub(r"\s+", " ", ctx).strip()[-170:]})
    return out


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.casacalenda.cb.it"
    a = AdattatoreUrbi(host)
    print(f"COMUNE: {host}\n" + "=" * 74)

    base, db = a.scopri()
    print(f"1. scoperta   : {base}\n                DB_NAME={db}")
    time.sleep(PAUSA)

    nodi = a.albero()
    interessanti = {k: v for k, v in nodi.items() if ETICHETTE_BANDI.search(k)}
    print(f"2. albero     : {len(nodi)} nodi, {len(interessanti)} rilevanti per i bandi")
    for k, v in interessanti.items():
        print(f"                [{v['nodo']:>4}] {v['programma']}  {k[:52]}")
    time.sleep(PAUSA)

    print("3. documenti  :")
    trovati = []
    for k, v in interessanti.items():
        try:
            docs, url = a.documenti(v["nodo"], v["programma"])
        except Exception as e:
            print(f"                {k[:40]:<42} ERRORE {type(e).__name__}")
            continue
        print(f"                {k[:40]:<42} {len(docs):>3} documenti")
        for d in docs:
            d["sezione"] = k
        trovati += docs
        time.sleep(PAUSA)

    if not trovati:
        print("\nNessun documento. (Plausibile: comuni piccoli con sezioni vuote.)")
        return

    print(f"\n4. estrazione : provo i primi documenti fino a trovare una scadenza")
    esiti = []
    for d in trovati[:6]:
        try:
            r = a.testo(d["url"])
        except Exception as e:
            print(f"   - {d['file'][:40]:<42} ERRORE {type(e).__name__}"); continue
        sc = trova_scadenze(r["testo"])
        esiti.append({**{k: v for k, v in d.items() if k != "url"},
                      "doc": {k: v for k, v in r.items() if k != "testo"},
                      "scadenze": sc[:3]})
        print(f"   - {d['file'][:38]:<40} {r['tipo']:<10} "
              f"{r.get('pagine','?')}p  scadenze:{len(sc)}")
        if sc:
            print(f"     >>> {sc[0]['data']}  (spia: '{sc[0]['spia']}')")
            print(f"         ...{sc[0]['contesto']}")
            break
        time.sleep(PAUSA)

    with open("urbi_esiti.json", "w") as f:
        json.dump({"comune": host, "base": base, "db": db,
                   "nodi_rilevanti": interessanti, "documenti": esiti},
                  f, indent=2, ensure_ascii=False)
    print("\nDettaglio in spike/urbi_esiti.json")


if __name__ == "__main__":
    main()

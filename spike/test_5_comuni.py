#!/usr/bin/env python3
"""
Spike: test end-to-end su 5 comuni rappresentativi.

Domanda a cui risponde: partendo dalla sola homepage, si arriva al testo di un
bando con la sua scadenza? E quanto differisce il percorso per famiglia di
fornitore?

NON usa LLM: la parte falsificabile e' ARRIVARE al documento, non interpretarlo.
La qualita' dell'estrazione e' il benchmark OCR, separato.

Stadi:
  A) discover  - dalla homepage, trova la sezione albo/bandi/trasparenza
  B) list      - da quella sezione, enumera i documenti
  C) reach     - scarica un documento, estrai testo, cerca una data di scadenza
"""
import re, sys, json, time, urllib.request, urllib.parse
from html.parser import HTMLParser

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
TIMEOUT = 30
PAUSA = 1.5   # cortesia verso gli enti: mai raffiche

# (nome, host, cms del sito pubblico, fornitore albo atteso)
COMUNI = [
    ("Cercemaggiore",      "www.comune.cercemaggiore.cb.it",     "Halley",     "Halley"),
    ("Casacalenda",        "www.comune.casacalenda.cb.it",       "WP-AGID",    "URBI"),
    ("Baranello",          "www.comune.baranello.cb.it",         "WP-AGID",    "Halley"),   # caso misto
    ("Acquaviva Collecroce","www.comune.acquavivacollecroce.cb.it","Municipium","HyperSIC"),
    ("Campobasso",         "www.comune.campobasso.it",           "?",          "?"),        # capoluogo
]

# parole che segnalano la sezione giusta, con peso
KEYWORD_PESI = [
    (r"albo[-_ ]?pretorio", 10), (r"bandi[-_ ]?e[-_ ]?gare", 8), (r"\bbandi\b", 7),
    (r"amministrazione[-_ ]?trasparente", 6), (r"documenti[-_ ]?e[-_ ]?dati", 5),
    (r"\bavvisi\b", 5), (r"\bconcorsi\b", 4), (r"trasparenza", 4),
    (r"bandi[-_ ]?di[-_ ]?concorso", 6), (r"\bdeterminazioni\b", 3), (r"\bdelibere\b", 3),
]

DATA_RX = re.compile(r"\b([0-3]?\d)[/\-.]([01]?\d)[/\-.](20\d\2)\b")
DATA_TESTUALE_RX = re.compile(
    r"\b[0-3]?\d\s+(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre)\s+20\d\d\b", re.I)
SCADENZA_RX = re.compile(r"scaden|entro\s+il|termine\s+(?:ultimo|di\s+presentazione)|"
                         r"perentorio|ore\s+\d{1,2}[:.]\d{2}", re.I)


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.out = []
        self._href = None; self._txt = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            d = dict(attrs); self._href = d.get("href"); self._txt = []
    def handle_data(self, data):
        if self._href is not None: self._txt.append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.out.append((self._href, " ".join(self._txt).strip()[:120]))
            self._href = None; self._txt = []


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read()
        final = r.geturl()
    if binary:
        return raw, final
    for enc in ("utf-8", "latin-1"):
        try: return raw.decode(enc), final
        except UnicodeDecodeError: continue
    return raw.decode("utf-8", "replace"), final


def estrai_link(html, base):
    p = Links()
    try: p.feed(html)
    except Exception: pass
    out = []
    for href, txt in p.out:
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        out.append((urllib.parse.urljoin(base, href), txt))
    return out


def punteggio(url, testo):
    blob = f"{url} {testo}".lower()
    return sum(peso for rx, peso in KEYWORD_PESI if re.search(rx, blob))


def stadio_a(host):
    """Dalla homepage, trova i candidati per la sezione albo/bandi."""
    html, base = get(f"https://{host}")
    link = estrai_link(html, base)
    seg = {}
    for u, t in link:
        s = punteggio(u, t)
        if s > 0 and (u.rstrip("/"), ) not in seg:
            k = u.rstrip("/")
            if k not in seg or s > seg[k][0]:
                seg[k] = (s, t)
    ordinati = sorted(((s, u, t) for u, (s, t) in seg.items()), reverse=True)
    host_base = urllib.parse.urlparse(base).netloc
    esterni = [(s, u, t) for s, u, t in ordinati
               if urllib.parse.urlparse(u).netloc != host_base]
    return ordinati, esterni, len(link)


def stadio_b(url):
    """Dalla sezione, enumera documenti (PDF diretti o pagine di dettaglio)."""
    html, base = get(url)
    link = estrai_link(html, base)
    pdf = [(u, t) for u, t in link if ".pdf" in u.lower()]
    dett = [(u, t) for u, t in link
            if re.search(r"/(bando|avviso|determin|deliber|atto|documento|news|novita)", u, re.I)]
    return pdf, dett, len(link)


def stadio_c(url):
    """Scarica un documento, estrai testo, cerca date e segnali di scadenza."""
    raw, final = get(url, binary=True)
    if raw[:4] != b"%PDF":
        return {"tipo": "NON-PDF", "byte": len(raw)}
    import fitz
    import io
    d = fitz.open(stream=raw, filetype="pdf")
    testo = "\n".join(pg.get_text() for pg in d)
    npag = len(d); d.close()
    cpp = len(testo.strip()) / npag if npag else 0
    date = DATA_RX.findall(testo) + [m.group(0) for m in DATA_TESTUALE_RX.finditer(testo)]
    return {
        "tipo": "TESTO" if cpp > 200 else ("SCANSIONE" if cpp < 50 else "MISTO"),
        "pagine": npag, "char_per_pagina": round(cpp),
        "date_trovate": len(date),
        "esempio_data": (date[0] if date else None),
        "segnale_scadenza": bool(SCADENZA_RX.search(testo)),
        "byte": len(raw),
    }


def main():
    esiti = []
    for nome, host, cms, albo_atteso in COMUNI:
        print(f"\n{'='*70}\n{nome}  [{cms} / albo atteso: {albo_atteso}]\n{'='*70}")
        e = {"comune": nome, "host": host, "cms": cms, "albo_atteso": albo_atteso}
        # --- A
        try:
            cand, esterni, tot = stadio_a(host)
            e["A"] = "OK"; e["link_homepage"] = tot; e["candidati"] = len(cand)
            e["albo_su_dominio_terzo"] = len(esterni) > 0
            print(f"  A) discover : {tot} link, {len(cand)} candidati")
            for s, u, t in cand[:4]:
                marca = "  [DOMINIO TERZO]" if urllib.parse.urlparse(u).netloc != host else ""
                print(f"       {s:>3}  {u[:88]}{marca}")
            if not cand:
                e["A"] = "NESSUN CANDIDATO"; esiti.append(e); continue
        except Exception as ex:
            e["A"] = f"FALLITO: {type(ex).__name__}: {ex}"; print(f"  A) FALLITO: {ex}")
            esiti.append(e); continue
        time.sleep(PAUSA)
        # --- B
        scelto = None
        for s, u, t in cand[:5]:
            try:
                pdf, dett, tot_l = stadio_b(u)
                print(f"  B) list     : {u[:70]}\n"
                      f"       {len(pdf)} PDF diretti, {len(dett)} pagine di dettaglio, {tot_l} link")
                if pdf or dett:
                    scelto = (u, pdf, dett); e["B"] = "OK"
                    e["sezione"] = u; e["pdf_diretti"] = len(pdf); e["dettagli"] = len(dett)
                    break
            except Exception as ex:
                print(f"  B) {u[:60]} -> {type(ex).__name__}")
            time.sleep(PAUSA)
        if not scelto:
            e["B"] = "NESSUN DOCUMENTO RAGGIUNTO"; print("  B) nessun documento raggiunto")
            esiti.append(e); continue
        # --- C
        _, pdf, dett = scelto
        target = pdf[0][0] if pdf else None
        if not target and dett:
            try:
                p2, _, _ = stadio_b(dett[0][0])
                target = p2[0][0] if p2 else None
                if target: print(f"       (PDF trovato scendendo di un livello)")
            except Exception: pass
        if not target:
            e["C"] = "NESSUN PDF"; print("  C) nessun PDF raggiungibile")
            esiti.append(e); continue
        try:
            r = stadio_c(target)
            e["C"] = "OK"; e.update({f"doc_{k}": v for k, v in r.items()})
            print(f"  C) reach    : {target[:80]}\n       {r}")
        except Exception as ex:
            e["C"] = f"FALLITO: {type(ex).__name__}"; print(f"  C) FALLITO: {ex}")
        esiti.append(e)
        time.sleep(PAUSA)

    print(f"\n\n{'='*70}\nRIEPILOGO\n{'='*70}")
    print(f"{'comune':<22}{'A':<6}{'B':<6}{'C':<6}{'doc':<12}{'scad?':<7}terzo")
    for e in esiti:
        print(f"{e['comune']:<22}"
              f"{('OK' if e.get('A')=='OK' else 'KO'):<6}"
              f"{('OK' if e.get('B')=='OK' else 'KO'):<6}"
              f"{('OK' if e.get('C')=='OK' else 'KO'):<6}"
              f"{str(e.get('doc_tipo','-')):<12}"
              f"{str(e.get('doc_segnale_scadenza','-')):<7}"
              f"{e.get('albo_su_dominio_terzo','-')}")
    with open("esiti.json", "w") as f:
        json.dump(esiti, f, indent=2, ensure_ascii=False)
    print("\nDettaglio in spike/esiti.json")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Adattatore Halley variante EG — il secondo prodotto Halley.

Diverso dal portale `zf`: qui l'intera Amministrazione Trasparente vive sul
DOMINIO DEL COMUNE, servita da programmi `EG0/EGSCHTST<nn>.HBL`.

  homepage -> /amministrazione/trasparenza/trasparenza.html   (albero)
    -> EG0/EGSCHTST<nn>.HBL?en=<token>&MESSA=PUBBLICA&SRL=<n>  (sezione)
       ├─ MESSA=CSV                    -> export CSV della sezione
       └─ /amministrazione/trasparenza/bandi_di_gara/scheda_bando_nuovo_<n>.html

Trappole:
  * `en=<token>` e `SRL=<n>` sono ENTRAMBI per-comune: vanno letti dall'albero,
    mai riusati da un altro comune (assumerli produce 502).
  * encoding ISO-8859-1.
  * il CSV esiste ma e' magro (OGGETTO_BANDO;CIG_BANDO;LINK_BDNCP): niente
    scadenza. Serve comunque come indice.

Uso: python3 halley_eg_adapter.py [host-comune]
"""
import re, sys, csv, io, html, json, time, urllib.request, urllib.error, urllib.parse

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 40, 1.2

INTERESSANTI = re.compile(
    r"bandi di gara|bandi di concorso|avvisi|sovvenzioni|contributi|"
    r"singole procedure|atti delle amministrazioni aggiudicatrici", re.I)


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw, hdr = r.read(), dict(r.headers)
    return (raw, hdr) if binary else (raw.decode("iso-8859-1", "replace"), hdr)


def piano(fr):
    fr = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fr, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fr))).strip()


class AdattatoreHalleyEG:
    def __init__(self, host):
        self.host = host
        self.base = f"https://{host}"

    def albero(self):
        """Etichetta -> URL di sezione. Qui vivono `en` e `SRL`, per-comune."""
        for via in ("/amministrazione/trasparenza/trasparenza.html",
                    "/amministrazione/trasparenza/"):
            try:
                pag, _ = get(self.base + via)
            except Exception:
                continue
            P = html.unescape(pag)
            nodi = {}
            for m in re.finditer(
                    r"""href\s*=\s*(["'])([^"']*EG\d*/[A-Z0-9_]+\.HBL\?[^"']*)\1[^>]*>(.*?)</a>""",
                    P, re.S | re.I):
                url, testo = m.group(2), piano(m.group(3))
                if not testo:
                    continue
                nodi.setdefault(testo, urllib.parse.urljoin(self.base, url))
            if nodi:
                return nodi
        raise RuntimeError("albero EG non trovato")

    @staticmethod
    def csv_sezione(url_sezione):
        """Stessa URL con MESSA=CSV. Ritorna righe, o None se la sezione non lo offre."""
        u = re.sub(r"MESSA=[A-Z]+", "MESSA=CSV", url_sezione)
        try:
            raw, hdr = get(u, binary=True)
        except urllib.error.HTTPError:
            return None                      # 502 = sezione senza export
        except Exception:
            return None
        testo = raw.decode("iso-8859-1", "replace")
        prima = testo.splitlines()[0] if testo.splitlines() else ""
        if "<" in prima or ";" not in prima:
            return None
        return list(csv.DictReader(io.StringIO(testo), delimiter=";"))

    def documenti(self, url_sezione):
        """Schede bando (HTML statico sul dominio del comune) e PDF diretti."""
        pag, _ = get(url_sezione)
        P = html.unescape(pag)
        schede = sorted(set(urllib.parse.urljoin(self.base, m) for m in re.findall(
            r"""/amministrazione/[a-z_/]*(?:bandi|avvisi|concors)[a-z_/]*/[a-z_0-9]+\.html""",
            P, re.I)))
        pdf = sorted(set(urllib.parse.urljoin(self.base, m.group(2)) for m in re.finditer(
            r"""href\s*=\s*(["'])([^"']+\.pdf[^"']*)\1""", P, re.I)))
        return schede, pdf

    def scheda(self, url):
        pag, _ = get(url)
        P = html.unescape(pag)
        pdf = sorted(set(urllib.parse.urljoin(url, m.group(2)) for m in re.finditer(
            r"""href\s*=\s*(["'])([^"']+\.pdf[^"']*)\1""", P, re.I)))
        return piano(P), pdf


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.agnone.is.it"
    a = AdattatoreHalleyEG(host)
    print(f"COMUNE: {host}\n" + "=" * 74)
    try:
        nodi = a.albero()
    except Exception as e:
        print(f"  albero KO: {e}"); return
    inter = {k: v for k, v in nodi.items() if INTERESSANTI.search(k)}
    tok = re.search(r"en=([a-z0-9]+)", next(iter(nodi.values())))
    print(f"1. albero     : {len(nodi)} nodi, {len(inter)} rilevanti "
          f"(token en={tok.group(1) if tok else '?'})")
    for k, v in list(inter.items())[:8]:
        srl = re.search(r"SRL=(\d+)", v)
        print(f"                [SRL={srl.group(1) if srl else '?':>4}] {k[:56]}")
    time.sleep(PAUSA)

    print("\n2. export CSV :")
    tot_csv = 0
    for k, v in inter.items():
        r = a.csv_sezione(v)
        if r is None:
            print(f"                {k[:44]:<46} non offerto")
        else:
            tot_csv += len(r)
            col = list(r[0].keys()) if r else []
            print(f"                {k[:44]:<46} {len(r):>3} righe  {col}")
        time.sleep(PAUSA)

    print("\n3. documenti  :")
    for k, v in list(inter.items())[:4]:
        try:
            schede, pdf = a.documenti(v)
        except Exception as e:
            print(f"                {k[:44]:<46} {type(e).__name__}"); continue
        print(f"                {k[:44]:<46} schede {len(schede):>3}, pdf {len(pdf):>3}")
        if schede:
            try:
                testo, allegati = a.scheda(schede[0])
                print(f"                   scheda esempio: {len(allegati)} allegati "
                      f"| {testo[:70]}")
            except Exception as e:
                print(f"                   scheda KO: {type(e).__name__}")
        time.sleep(PAUSA)
    print(f"\nrighe CSV totali: {tot_csv}")


if __name__ == "__main__":
    main()

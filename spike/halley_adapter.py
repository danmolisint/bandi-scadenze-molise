#!/usr/bin/env python3
"""
Adattatore Halley — dal sito del comune al bando con la sua scadenza.

Halley espone un portale separato ("zf") che ospita albo pretorio, atti
amministrativi e bandi di gara:

  homepage comune
    -> scopre il portale zf:  https://<sub>.halleyweb.it/<slug>/zf/index.php
                          o:  https://<slug>.halleyegov.it/...
    -> <base>/bandi-di-gara/bandi-di-gara/elenco/sezione/attivi   elenco bandi
    -> .../bando/sezione/attivi/cigBando/<CIG>/serialBando/<N>    scheda
    -> .../allegato/procedura/EG/serialAllegato/<N>               allegato

Differenze rispetto a URBI, tutte trappole reali:
  * encoding ISO-8859-1 (non UTF-8): decodificare male rompe gli accenti
  * la scadenza e' spesso gia' DATO STRUTTURATO nella tabella di elenco,
    non solo dentro il PDF
  * gli allegati non hanno estensione nell'URL: il tipo si scopre dai byte

Uso:
    python3 halley_adapter.py                  # Cercemaggiore
    python3 halley_adapter.py <host-comune>
"""
import re, sys, csv, io, html, json, time, urllib.request, urllib.error, urllib.parse

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 40, 1.5

SEZIONI = [
    ("bandi di gara attivi", "bandi-di-gara/bandi-di-gara/elenco/sezione/attivi"),
    ("avvisi",               "bandi-gara/avvisi/avvisi"),
    ("determine",            "atti-amministrativi/determine"),
    ("delibere",             "atti-amministrativi/delibere"),
]

MESI = ("gennaio febbraio marzo aprile maggio giugno luglio agosto "
        "settembre ottobre novembre dicembre").split()
RX_DATA = re.compile(r"\b([0-3]?\d)[/\-.]([01]?\d)[/\-.](20\d\d)\b")
RX_DATA_TXT = re.compile(r"\b[0-3]?\d\s+(?:" + "|".join(MESI) + r")\s+20\d\d\b", re.I)
RX_SCADENZA = re.compile(
    r"(scaden\w*|entro\s+(?:e\s+non\s+oltre\s+)?(?:il|le)|termine\s+perentorio|"
    r"termine\s+ultimo|a\s+pena\s+di\s+esclusione)", re.I)


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw, final, hdr = r.read(), r.geturl(), dict(r.headers)
    if binary:
        return raw, final, hdr
    # Halley serve ISO-8859-1; provarlo PRIMA di utf-8 evita accenti rotti
    ct = (hdr.get("Content-Type") or "").lower()
    ordine = ("iso-8859-1", "utf-8") if "8859" in ct else ("utf-8", "iso-8859-1")
    for enc in ordine:
        try:
            return raw.decode(enc), final, hdr
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), final, hdr


def testo_piano(frammento):
    f = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", frammento, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", f))).strip()


class AdattatoreHalley:
    def __init__(self, host_comune):
        self.host_comune = host_comune
        self.base = None     # https://<host>/<slug>/zf/index.php

    def scopri(self):
        pagina, _, _ = get(f"https://{self.host_comune}")
        p = html.unescape(pagina)
        m = re.search(r"https?://([A-Za-z0-9.\-]+)/([A-Za-z0-9_\-]+)/zf/index\.php", p, re.I)
        if m:
            self.base = f"https://{m.group(1)}/{m.group(2)}/zf/index.php"
            return self.base
        # variante halleyegov: il portale zf sta sullo stesso host
        m = re.search(r"https?://([A-Za-z0-9\-]+\.halley(?:egov|web)\.[a-z.]+)", p, re.I)
        if m:
            host = m.group(1)
            slug = host.split(".")[0]
            for cand in (f"https://{host}/{slug}/zf/index.php",
                         f"https://{host}/zf/index.php"):
                try:
                    get(f"{cand}/trasparenza/index/index")
                    self.base = cand
                    return self.base
                except Exception:
                    continue
        # Fallback: la pagina /amministrazione/trasparenza/trasparenza.html e'
        # lo standard Halley sul dominio del comune e linka il portale zf.
        # NB: comuni piccoli delegano all'UNIONE DEI COMUNI, quindi lo slug del
        # portale NON e' il nome del comune (es. sanbiase -> ucmedsann).
        for via in (f"https://{self.host_comune}/amministrazione/trasparenza/trasparenza.html",
                    f"https://{self.host_comune}/amministrazione/trasparenza/"):
            try:
                pag2, _, _ = get(via)
            except Exception:
                continue
            m = re.search(r"https?://([A-Za-z0-9.\-]+)/([A-Za-z0-9_\-]+)/zf/index\.php",
                          html.unescape(pag2), re.I)
            if m:
                self.base = f"https://{m.group(1)}/{m.group(2)}/zf/index.php"
                return self.base
        # Ultimo tentativo, e vale molto: alcuni comuni NON linkano il portale zf
        # dalla homepage ne' dalla pagina trasparenza (lo espongono solo dentro
        # una sezione EG). Agnone e' il caso tipico: via EG si prendono 39
        # documenti, via zf 647 CON il CSV ricco. Quindi si sonda per slug.
        # Alcuni slug NON si derivano dall'host. Campobasso e' `campobasso2`:
        # scoperto solo renderizzando il sito (Angular) e leggendo i suoi link.
        # Quando la derivazione fallisce serve una deroga esplicita, non un
        # tentativo piu' furbo.
        DEROGHE = {
            "www.comune.campobasso.it": "campobasso2",
        }
        slug = DEROGHE.get(self.host_comune)
        if not slug:
            slug = re.sub(r"\.(it|eu|com)$", "", self.host_comune)
            slug = slug.replace("www.", "").replace("comune.", "").split(".")[0]
        for host_zf in ("www.halleyweb.com", "halleyweb.com", f"{slug}.halleyweb.it"):
            cand = (f"https://{host_zf}/{slug}/zf/index.php"
                    if "halleyweb.com" in host_zf
                    else f"https://{host_zf}/{slug}/zf/index.php")
            try:
                get(f"{cand}/trasparenza/index/index")
                self.base = cand
                return self.base
            except Exception:
                continue
        raise RuntimeError("portale Halley zf non trovato dalla homepage")

    def csv_atti(self, tipo, anno):
        """Export CSV nativo di Halley — la via maestra per gli atti.

        `<base>/atti-amministrativi/<tipo>/csv?anno=<YYYY>&ricerca=1`
        Restituisce metadati GIA' STRUTTURATI (oggetto, numero, date di
        pubblicazione, ufficio): niente scraping HTML, niente LLM per i metadati.
        Serve `ricerca=1`, altrimenti risponde "Occorre selezionare almeno un anno".
        """
        url = f"{self.base}/atti-amministrativi/{tipo}/csv?anno={anno}&ricerca=1"
        raw, _, hdr = get(url, binary=True)
        ct = (hdr.get("Content-Type", "") + hdr.get("Content-Disposition", "")).lower()
        if "csv" not in ct:
            raise RuntimeError(f"risposta non CSV per {tipo}/{anno}")
        testo = raw.decode("iso-8859-1")           # Halley serve ISO-8859-1
        righe = list(csv.DictReader(io.StringIO(testo), delimiter=";"))
        return righe, url

    def elenco(self, percorso):
        """Righe di una tabella di elenco: celle + link di dettaglio."""
        pagina, _, _ = get(f"{self.base}/{percorso}")
        P = html.unescape(pagina)
        righe = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", P, re.S | re.I):
            celle = [testo_piano(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
            celle = [c for c in celle if c]
            link = re.findall(r'''href\s*=\s*["']([^"']*/zf/index\.php/[^"']+)["']''', tr)
            dett = [l for l in link if re.search(r"/(bando|dettaglio|atto|allegato)/", l)]
            if celle and dett:
                righe.append({"celle": celle, "dettaglio": urllib.parse.urljoin(self.base, dett[0])})
        return righe

    def scheda(self, url):
        """Campi strutturati + allegati di una scheda."""
        pagina, _, _ = get(url)
        P = html.unescape(pagina)
        campi = {}
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", P, re.S | re.I):
            c = [testo_piano(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
            c = [x for x in c if x]
            if len(c) == 2 and len(c[0]) < 60:
                campi[c[0]] = c[1]
        alleg = sorted(set(urllib.parse.urljoin(self.base, h) for h in re.findall(
            r'''href\s*=\s*["']([^"']*/allegato/[^"']+)["']''', P)))
        return campi, alleg, testo_piano(P)

    @staticmethod
    def documento(url):
        raw, _, hdr = get(url, binary=True)
        if raw[:4] != b"%PDF":
            return {"tipo": "NON-PDF", "byte": len(raw),
                    "content_type": hdr.get("Content-Type", "?"), "testo": ""}
        import fitz
        d = fitz.open(stream=raw, filetype="pdf")
        t = "\n".join(pg.get_text() for pg in d); n = len(d); d.close()
        cpp = len(t.strip()) / n if n else 0
        return {"tipo": "TESTO" if cpp > 200 else ("SCANSIONE" if cpp < 50 else "MISTO"),
                "pagine": n, "char_per_pagina": round(cpp), "byte": len(raw), "testo": t}


def scadenze_da_testo(t):
    out = []
    for m in list(RX_DATA.finditer(t)) + list(RX_DATA_TXT.finditer(t)):
        ctx = t[max(0, m.start() - 150):m.end() + 60]
        s = RX_SCADENZA.search(ctx)
        if s:
            out.append({"data": m.group(0), "spia": s.group(0),
                        "contesto": re.sub(r"\s+", " ", ctx).strip()[-170:]})
    return out


def scadenza_da_campi(campi):
    for k, v in campi.items():
        if re.search(r"scaden|termine", k, re.I) and RX_DATA.search(v):
            return {"campo": k, "data": RX_DATA.search(v).group(0)}
    return None


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.cercemaggiore.cb.it"
    a = AdattatoreHalley(host)
    print(f"COMUNE: {host}\n" + "=" * 74)
    base = a.scopri()
    print(f"1. scoperta   : {base}")
    time.sleep(PAUSA)

    print("2. CSV atti   : (via maestra — metadati gia' strutturati)")
    anno = 2026
    csv_tot = 0
    for tipo in ("determine", "delibere"):
        try:
            righe, _ = a.csv_atti(tipo, anno)
            csv_tot += len(righe)
            col = list(righe[0].keys()) if righe else []
            print(f"                {tipo:<12} {len(righe):>4} atti {anno}  ({len(col)} colonne)")
            if righe:
                r = righe[0]
                ogg = next((v for k, v in r.items() if k and "ggett" in k), "")
                dt = next((v for k, v in r.items() if k and k.strip().lower().startswith("data")), "")
                print(f"                             es. {dt}  {ogg[:64]}")
        except Exception as e:
            print(f"                {tipo:<12} non disponibile ({type(e).__name__})")
        time.sleep(PAUSA)

    print("3. sezioni    :")
    tutte = []
    for nome, perc in SEZIONI:
        try:
            righe = a.elenco(perc)
            print(f"                {nome:<24} {len(righe):>3} righe")
            for r in righe:
                r["sezione"] = nome
            tutte += righe
        except urllib.error.HTTPError as e:
            print(f"                {nome:<24} HTTP {e.code}")
        except Exception as e:
            print(f"                {nome:<24} {type(e).__name__}")
        time.sleep(PAUSA)

    if not tutte:
        print("\nNessuna riga trovata."); return

    print(f"\n4. schede     : apro le prime, cerco la scadenza")
    esiti = []
    for r in tutte[:5]:
        try:
            campi, alleg, piano = a.scheda(r["dettaglio"])
        except Exception as e:
            print(f"   - {type(e).__name__} su {r['dettaglio'][:60]}"); continue
        sc_campo = scadenza_da_campi(campi)
        sc_testo = scadenze_da_testo(piano)
        titolo = max(r["celle"], key=len)[:60]
        print(f"   - [{r['sezione']}] {titolo}")
        print(f"     campi:{len(campi)} allegati:{len(alleg)} "
              f"scadenza-strutturata:{'SI' if sc_campo else 'no'} "
              f"date-con-spia:{len(sc_testo)}")
        if sc_campo:
            print(f"     >>> {sc_campo['data']}  (campo: '{sc_campo['campo']}')")
        elif sc_testo:
            print(f"     >>> {sc_testo[0]['data']}  (spia: '{sc_testo[0]['spia']}')")
        e = {"sezione": r["sezione"], "titolo": titolo, "campi": campi,
             "n_allegati": len(alleg), "scadenza_campo": sc_campo,
             "scadenze_testo": sc_testo[:2]}
        # se la scadenza non e' strutturata, prova il primo allegato
        if not sc_campo and not sc_testo and alleg:
            try:
                d = a.documento(alleg[0])
                sc = scadenze_da_testo(d.get("testo", ""))
                e["allegato"] = {k: v for k, v in d.items() if k != "testo"}
                e["scadenze_allegato"] = sc[:2]
                print(f"     allegato: {d['tipo']} {d.get('pagine','?')}p  scadenze:{len(sc)}")
                if sc:
                    print(f"     >>> {sc[0]['data']}  (spia: '{sc[0]['spia']}', dal PDF)")
            except Exception as ex:
                print(f"     allegato KO: {type(ex).__name__}")
        esiti.append(e)
        time.sleep(PAUSA)

    with open("halley_esiti.json", "w") as f:
        json.dump({"comune": host, "base": base, "schede": esiti}, f,
                  indent=2, ensure_ascii=False)
    print("\nDettaglio in spike/halley_esiti.json")


if __name__ == "__main__":
    main()

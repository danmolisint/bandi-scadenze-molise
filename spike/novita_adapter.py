#!/usr/bin/env python3
"""
Adattatore Novità — il flusso corrente dei comuni, che finora non leggevamo.

Scoperto diagnosticando un'asimmetria: 8 comuni Municipium producevano piu'
scadenze aperte di 115 comuni Halley/URBI messi insieme. La causa non era che
Municipium fosse piu' attivo — era che di Municipium leggevamo le *news*, e
degli altri solo Amministrazione Trasparente e atti, cioe' gli archivi.

Le novita' sono dove vivono gli avvisi ai cittadini: rimborsi farmaci, servizi
scolastici, contributi. Esattamente il pivot cittadini.

Due forme:
  * **Halley**  `/novita/<categoria>/novita_<N>.html`
    ⚠️ NESSUNA pagina indice: `/novita/` risponde 200 con 109 byte vuoti.
    Gli avvisi si trovano solo dalla homepage — ma gli ID sono SEQUENZIALI,
    quindi dal massimo visto si cammina a ritroso.
  * **WordPress-AGID**  `/novita/<slug>/`, con indice `/novita/` funzionante.
"""
import re, sys, html, time, urllib.request, urllib.error, urllib.parse

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 30, 0.8

RX_DATA = re.compile(r"Data:?\s*([0-3]?\d)[-/.]([01]?\d)[-/.](20\d\d)", re.I)


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw, hdr = r.read(), dict(r.headers)
    if binary:
        return raw, hdr
    ct = (hdr.get("Content-Type") or "").lower()
    ordine = ("iso-8859-1", "utf-8") if "8859" in ct else ("utf-8", "iso-8859-1")
    for enc in ordine:
        try:
            return raw.decode(enc), hdr
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), hdr


def piano(fr):
    fr = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fr, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fr))).strip()


class AdattatoreNovita:
    def __init__(self, host):
        self.host = host.replace("https://", "").replace("http://", "").rstrip("/")
        self.base = f"https://{self.host}"

    def elenco(self, indietro=25):
        """URL delle novita' recenti. Ritorna lista di (url, forma)."""
        try:
            pag, _ = get(self.base)
        except Exception:
            return []
        P = html.unescape(pag)

        # --- forma Halley: id sequenziali
        halley = re.findall(r"/novita/([a-z_]+)/novita_(\d+)\.html", P)
        if halley:
            categorie = {}
            for cat, n in halley:
                categorie.setdefault(cat, []).append(int(n))
            out = []
            for cat, numeri in categorie.items():
                alto = max(numeri)
                # gli ID sono sequenziali ma con buchi: si cammina a ritroso
                for n in range(alto, max(0, alto - indietro), -1):
                    out.append((f"{self.base}/novita/{cat}/novita_{n}.html", "halley"))
            return out

        # --- forma WordPress-AGID: indice + slug
        try:
            idx, _ = get(f"{self.base}/novita/")
            I = html.unescape(idx)
            slug = sorted(set(re.findall(r"/novita/([a-z0-9\-]{4,70})/", I)))
            return [(f"{self.base}/novita/{s}/", "wp-agid") for s in slug]
        except Exception:
            pass
        return []

    def scheda(self, url):
        """Titolo, data, testo e allegati di una novita'."""
        pag, _ = get(url)
        P = html.unescape(pag)
        testo = piano(P)
        m = re.search(r"<h1[^>]*>(.*?)</h1>", P, re.S | re.I)
        titolo = piano(m.group(1)) if m else ""
        d = RX_DATA.search(testo)
        data = None
        if d:
            g, me, a = d.groups()
            try:
                import datetime
                data = datetime.date(int(a), int(me), int(g)).isoformat()
            except ValueError:
                pass
        pdf = sorted(set(urllib.parse.urljoin(url, x) for x in
                         re.findall(r"""href\s*=\s*["']([^"']+\.pdf[^"']*)["']""", P, re.I)))
        return {"titolo": titolo, "data": data, "testo": testo, "pdf": pdf}


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.cercemaggiore.cb.it"
    a = AdattatoreNovita(host)
    urls = a.elenco()
    print(f"COMUNE: {host}\n  candidati: {len(urls)}"
          + (f"  (forma {urls[0][1]})" if urls else ""))
    trovate = 0
    for u, forma in urls[:14]:
        try:
            s = a.scheda(u)
        except urllib.error.HTTPError:
            continue
        except Exception:
            continue
        if not s["titolo"]:
            continue
        trovate += 1
        print(f"   [{s['data'] or '—'}] {s['titolo'][:58]}  pdf:{len(s['pdf'])}")
        time.sleep(PAUSA)
    print(f"  novita' valide: {trovate}")


if __name__ == "__main__":
    main()

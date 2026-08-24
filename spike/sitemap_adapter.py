#!/usr/bin/env python3
"""
Adattatore Sitemap — per i comuni che espongono il modello AGID completo.

Nato per Campobasso, ma generico: qualunque comune con `sitemap.xml` e i tipi
di contenuto AGID (`avviso`, `notizia`, `documento`, `evento`) si legge cosi'.

⚠️ **Campobasso non era "in JavaScript".** La homepage risponde 180 byte con un
`<meta http-equiv="refresh">` verso `/sito/`. curl e urllib seguono i redirect
HTTP, non i meta refresh: per due giorni e' sembrato un sito inaccessibile
mentre era solo un rimando in una riga di HTML.

⚠️ **robots.txt va rispettato.** Campobasso vieta `/sito/albo-pretorio/`:
quel percorso non si tocca, per quanto sia il piu' ricco. Gli avvisi e le
notizie sono esplicitamente permessi.
"""
import re, sys, html, time, urllib.request, urllib.error, urllib.parse

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 30, 0.7
TIPI = ("avviso", "notizia", "documento")

RX_META = re.compile(r"""<meta[^>]+http-equiv=["']?refresh["']?[^>]*content=["'][^"']*?URL=([^"'\s]+)""", re.I)
RX_DATA = re.compile(r"\b([0-3]?\d)[/\-.]([01]?\d)[/\-.](20\d\d)\b")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw, hdr, finale = r.read(), dict(r.headers), r.geturl()
    ct = (hdr.get("Content-Type") or "").lower()
    ordine = ("utf-8", "iso-8859-1") if "8859" not in ct else ("iso-8859-1", "utf-8")
    for enc in ordine:
        try:
            return raw.decode(enc), finale
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), finale


def segui_meta_refresh(url, salti=3):
    """Segue i <meta refresh>, che i client HTTP ignorano."""
    for _ in range(salti):
        pag, finale = get(url)
        m = RX_META.search(pag)
        if not m:
            return pag, finale
        url = urllib.parse.urljoin(finale, m.group(1))
    return get(url)


def piano(fr):
    fr = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fr, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fr))).strip()


class AdattatoreSitemap:
    def __init__(self, host):
        self.host = host.replace("https://", "").replace("http://", "").rstrip("/")
        self.base = f"https://{self.host}"
        self.vietati = []

    def robots(self):
        """Legge i Disallow. Non e' cortesia: e' la regola che ci siamo dati."""
        try:
            pag, _ = get(f"{self.base}/robots.txt")
        except Exception:
            return []
        self.vietati = [l.split(":", 1)[1].strip()
                        for l in pag.splitlines()
                        if l.lower().startswith("disallow:") and l.split(":", 1)[1].strip()]
        return self.vietati

    def permesso(self, url):
        p = urllib.parse.urlparse(url).path
        return not any(p.startswith(v.rstrip("*")) for v in self.vietati if v != "/")

    def trova_sitemap(self):
        try:
            pag, _ = get(f"{self.base}/robots.txt")
            m = re.search(r"(?im)^sitemap:\s*(\S+)", pag)
            if m:
                return m.group(1)
        except Exception:
            pass
        # ricaduta: la radice puo' essere un meta refresh verso /sito/
        try:
            _pag, finale = segui_meta_refresh(self.base)
            radice = finale.rstrip("/")
            return f"{radice}/sitemap.xml"
        except Exception:
            return None

    def elenco(self, tipi=TIPI):
        sm = self.trova_sitemap()
        if not sm:
            return []
        self.robots()
        try:
            xml, _ = get(sm)
        except Exception:
            return []
        url = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml)
        fuori = [u for u in url if not self.permesso(u)]
        dentro = [u for u in url
                  if self.permesso(u) and re.search(r"/(" + "|".join(tipi) + r")/", u)]
        return dentro, len(fuori)

    def scheda(self, url):
        pag, _ = get(url)
        P = html.unescape(pag)
        m = re.search(r"<h1[^>]*>(.*?)</h1>", P, re.S | re.I)
        titolo = piano(m.group(1)) if m else ""
        testo = piano(P)
        pdf = sorted(set(urllib.parse.urljoin(url, x) for x in
                         re.findall(r"""href\s*=\s*["']([^"']+\.pdf[^"']*)["']""", P, re.I)))
        return {"titolo": titolo, "testo": testo, "pdf": pdf}


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.campobasso.it"
    a = AdattatoreSitemap(host)
    print(f"COMUNE: {host}")
    print(f"  sitemap: {a.trova_sitemap()}")
    dentro, fuori = a.elenco()
    print(f"  robots Disallow: {a.vietati}")
    print(f"  URL utilizzabili: {len(dentro)}   esclusi da robots: {fuori}")
    for u in dentro[:5]:
        try:
            s = a.scheda(u)
            print(f"   {s['titolo'][:64]}  pdf:{len(s['pdf'])}")
        except Exception as e:
            print(f"   KO {type(e).__name__}")
        time.sleep(PAUSA)


if __name__ == "__main__":
    main()

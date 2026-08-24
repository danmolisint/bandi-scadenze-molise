#!/usr/bin/env python3
"""
Adattatore Municipium (Maggioli) — l'unico fornitore con una vera API pubblica.

Niente scraping: ogni comune Municipium espone un'API JSON senza autenticazione su
`https://<slug>-api.municipiumapp.it`.

  /api/v2/news          50 news piu' recenti, con `content` HTML integrale
  /api/v2/news/<id>     dettaglio, con `attachments` (PDF)
  /api/v2/events        eventi
  /api/v2/pages         pagine

Conseguenze rispetto agli altri tre adattatori:
  * la SCADENZA si estrae dal testo dell'API, spesso senza aprire un PDF;
  * niente HTML da parsare, niente encoding da indovinare;
  * ma **l'API NON pagina**: `page`, `per_page`, `limit`, `offset` restituiscono
    tutti le stesse 50 news. Si vede il flusso corrente, non l'archivio — il che
    combacia con la scelta di progetto di partire dal flusso.

I bandi qui non hanno una sezione dedicata: vivono come news. Il triage sul
titolo e' quindi piu' importante, non meno.

Uso: python3 municipium_adapter.py [host-comune]
"""
import re, sys, json, html, time, urllib.request, urllib.error

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT, PAUSA = 35, 0.8


def _get(url, json_atteso=True):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json,*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read()
    return json.loads(raw) if json_atteso else raw


def testo_piano(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


class AdattatoreMunicipium:
    def __init__(self, host_comune):
        self.host_comune = host_comune
        self.api = None

    def scopri(self):
        """Trova l'host dell'API dai riferimenti nella homepage del comune."""
        req = urllib.request.Request(f"https://{self.host_comune}",
                                     headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            pag = r.read().decode("utf-8", "replace")
        m = re.search(r"https://([a-z0-9\-]+-api\.municipiumapp\.it)", pag, re.I)
        if not m:
            raise RuntimeError("host API municipium non trovato")
        self.api = f"https://{m.group(1)}"
        return self.api

    def news(self):
        """Le 50 piu' recenti. L'API ignora ogni parametro di paginazione."""
        return _get(f"{self.api}/api/v2/news")

    def eventi(self):
        try:
            return _get(f"{self.api}/api/v2/events")
        except Exception:
            return []

    def dettaglio(self, id_news):
        """Dettaglio con `attachments`: e' l'unico modo di avere i PDF."""
        return _get(f"{self.api}/api/v2/news/{id_news}")

    @staticmethod
    def allegati(dett):
        out = []
        for a in (dett.get("attachments") or []):
            cloud, f = a.get("cloud") or "", a.get("file") or ""
            if f:
                out.append({"url": (cloud + f) if f.startswith("/") else f,
                            "estensione": a.get("extension"),
                            "byte": a.get("size")})
        return out


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "www.comune.acquavivacollecroce.cb.it"
    a = AdattatoreMunicipium(host)
    print(f"COMUNE: {host}\n" + "=" * 74)
    api = a.scopri()
    print(f"1. API        : {api}")

    n = a.news()
    ev = a.eventi()
    print(f"2. contenuti  : {len(n)} news, {len(ev)} eventi")
    if n:
        d = sorted(x["published_at"][:10] for x in n if x.get("published_at"))
        print(f"                pubblicate da {d[0]} a {d[-1]}")

    RX_D = re.compile(r"\b[0-3]?\d[/\-.][01]?\d[/\-.]20\d\d\b")
    RX_S = re.compile(r"scaden\w*|entro\s+(?:e\s+non\s+oltre\s+)?(?:il|le)|"
                      r"termine\s+perentorio|termine\s+ultimo", re.I)
    con_scadenza, con_allegati = [], 0
    for x in n:
        t = testo_piano((x.get("content") or "") + " " + (x.get("excerpt") or ""))
        for m in RX_D.finditer(t):
            if RX_S.search(t[max(0, m.start() - 150):m.end() + 60]):
                con_scadenza.append((x, m.group(0), t[max(0, m.start() - 110):m.end() + 40]))
                break

    print(f"3. scadenze   : {len(con_scadenza)}/{len(n)} news, estratte SENZA aprire PDF")
    for x, data, ctx in con_scadenza[:3]:
        print(f"   >>> {data}  {x['title'][:46]}")
        print(f"       ...{ctx}")

    print("4. allegati   : (dal dettaglio, solo sulle news con scadenza)")
    for x, _d, _c in con_scadenza[:3]:
        try:
            al = a.allegati(a.dettaglio(x["id"]))
            con_allegati += bool(al)
            print(f"   {x['id']}  {len(al)} allegati"
                  + (f"  es. {al[0]['url'].rsplit('/',1)[-1][:44]}" if al else ""))
        except Exception as e:
            print(f"   {x['id']}  KO {type(e).__name__}")
        time.sleep(PAUSA)


if __name__ == "__main__":
    main()

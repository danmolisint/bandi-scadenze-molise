#!/usr/bin/env python3
"""
Ingestione: fa girare gli adattatori sui comuni e scrive nel database.

Stadi (Sez. 4 del design):
  1 discover  -> l'adattatore trova la sezione                (negli adapter)
  2 fetch     -> dedup per url_hash                            (store.documento)
  3 normalize -> PDF -> testo                                  (qui)
  4 triage    -> si apre solo cio' che PUO' avere una scadenza  (qui)  <-- risparmio
  5 extract   -> regole, niente LLM in questa versione          (qui)
  6 resolve   -> gazetteer ISTAT, universo chiuso               (qui)
  7 store     -> provenance obbligatoria                       (store)
  8 gate      -> auto sopra soglia, coda sotto                 (store.fatto)

Uso:
    python3 pipeline/ingest.py            # 6 comuni di prova
    python3 pipeline/ingest.py --tutti    # tutti quelli riconosciuti
"""
import re, sys, json, time, pathlib, unicodedata, urllib.error

RADICE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "spike"))
sys.path.insert(0, str(RADICE / "pipeline"))

from store import Store, sha
from urbi_adapter import AdattatoreUrbi, trova_scadenze
from halley_adapter import AdattatoreHalley
from halley_eg_adapter import AdattatoreHalleyEG, INTERESSANTI
from municipium_adapter import AdattatoreMunicipium, testo_piano
from novita_adapter import AdattatoreNovita

PAUSA = 1.2

# --- stadio 4: triage. Un allegato su 5-18 e' il bando; gli altri sono
# capitolati, moduli, verbali. Il nome file e il titolo bastano quasi sempre,
# quindi il triage costa zero: e' una regexp, non un modello.
# Allargato al pivot cittadini: non solo gare, ma le misure che riguardano
# le persone — contributi, borse, bonus, graduatorie, assegnazioni.
TRIAGE_SI = re.compile(
    r"bando|avviso|concors|selezion|manifestazion.{0,12}interess|"
    r"domanda|candidatur|contribut|graduatori|"
    r"borsa\s+di\s+studio|buon[oi]\s+libr|voucher|bonus|sussidi|sostegno|"
    r"agevolazion|assegnazion|alloggi|mensa\s+scolastic|trasporto\s+scolastic|"
    r"assistenz|indenniz|rimbors", re.I)
TRIAGE_NO = re.compile(r"capitolat|planimetr|computo|elenco.{0,6}prezzi|dgue|"
                       r"verbale|aggiudicaz|determina.{0,6}di.{0,6}liquidaz", re.I)


def normalizza(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def triage(titolo, nome_file):
    """True = vale la pena aprirlo. Ritorna anche il motivo, per l'audit."""
    blob = f"{titolo or ''} {nome_file or ''}"
    if TRIAGE_NO.search(blob):
        return False, "escluso: allegato tecnico"
    if TRIAGE_SI.search(blob):
        return True, "incluso: parola-spia bando"
    return False, "escluso: nessuna spia"


MESI_IT = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto "
    "settembre ottobre novembre dicembre".split())}


def data_iso(s):
    """Normalizza una data italiana in ISO.

    Deve gestire ANCHE le date scritte a parole ("30 luglio 2026"): sono comuni
    negli atti, e senza questo restano con `valore_data` nullo — quindi
    invisibili per sempre alla vista `bandi_aperti`, che filtra su quel campo.
    Un fatto estratto ma mai mostrabile e' peggio di un fatto non estratto.
    """
    import datetime
    t = (s or "").strip()
    m = re.match(r"([0-3]?\d)[/\-.]([01]?\d)[/\-.](20\d\d)", t)
    if m:
        g, me, a = m.groups()
    else:
        m = re.match(r"([0-3]?\d)\s+([a-zA-Zàèéìòù]+)\s+(20\d\d)", t)
        if not m:
            return None
        g, nome, a = m.groups()
        me = MESI_IT.get(nome.lower())
        if not me:
            return None
    try:
        return datetime.date(int(a), int(me), int(g)).isoformat()
    except ValueError:
        return None


def carica_gazetteer():
    dati = json.loads((RADICE / "data" / "gazetteer_comuni.json").read_text())
    return {normalizza(c["sito"]): c for c in dati}, dati


def registra_contenuto(st, doc_id, testo):
    """Stadio 2-bis: dedup per CONTENUTO, non per URL.

    Lo stesso bando compare sotto URL diversi (gli URL URBI contengono token
    per-istanza: `AEFH=...`), quindi `url_hash` non li riconosce. Senza questo,
    lo stesso `BANDODICONCORSO.pdf` produce N volte la stessa scadenza.
    Ritorna True se il contenuto e' gia' stato visto altrove.
    """
    h = sha(testo or "")
    gemello = st.q("""SELECT id FROM documento
                      WHERE contenuto_hash=? AND id<>? LIMIT 1""", (h, doc_id)).fetchone()
    st.q("UPDATE documento SET contenuto_hash=? WHERE id=?", (h, doc_id))
    return bool(gemello)


def estrai_e_salva(st, doc_id, testo, estrattore="regole/v1"):
    """Stadio 5: estrazione a regole. La confidenza dipende dalla spia trovata."""
    n = 0
    for s in trova_scadenze(testo):
        spia = (s.get("spia") or "").lower()
        # una spia esplicita e perentoria vale piu' di un generico "scadenza"
        conf = 0.85 if re.search(r"entro e non oltre|termine perentorio|a pena di esclusione", spia) \
               else (0.70 if "entro il" in spia or "scaden" in spia else 0.55)
        _, nuovo = st.fatto(doc_id, "scadenza", s["data"], estrattore, conf,
                            contesto=s.get("contesto"), valore_data=data_iso(s["data"]))
        n += 1 if nuovo else 0
    return n


def ingerisci_urbi(st, com, host):
    a = AdattatoreUrbi(host)
    base, db = a.scopri()
    fid = st.fonte(com["istat"], "urbi", base, json.dumps({"db_name": db}))
    sid = st.scansione_inizio(fid)
    nuovi = noti = fatti = aperti = doppioni = 0
    try:
        nodi = a.albero()
        for nome, v in nodi.items():
            if not re.search(r"bandi di concorso|bandi di gara in corso|sovvenzioni", nome, re.I):
                continue
            docs, _ = a.documenti(v["nodo"], v["programma"])
            for d in docs:
                if d.get("genere") != "FILE":
                    continue
                did, nuovo = st.documento(fid, com["istat"], d["url"], sezione=nome,
                                          titolo=d["titolo"], nome_file=d.get("file"),
                                          genere="FILE")
                nuovi += nuovo; noti += (not nuovo)
                if not nuovo:
                    continue
                ok, _motivo = triage(d["titolo"], d.get("file"))
                if not ok:
                    continue
                try:
                    r = a.testo(d["url"]); aperti += 1
                except Exception:
                    continue
                st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
                     (r["tipo"], r.get("pagine"), r.get("byte"), did))
                if registra_contenuto(st, did, r.get("testo", "")):
                    doppioni += 1          # stesso file, altro URL: niente fatti
                else:
                    fatti += estrai_e_salva(st, did, r.get("testo", ""))
                time.sleep(PAUSA)
            time.sleep(PAUSA)
        st.scansione_fine(sid, "ok" if (nuovi or noti) else "vuoto", nuovi, noti, fatti)
    except Exception as e:
        st.scansione_fine(sid, "errore", nuovi, noti, fatti, f"{type(e).__name__}: {e}")
        raise
    return nuovi, noti, fatti, aperti, doppioni


def ingerisci_halley(st, com, host):
    a = AdattatoreHalley(host)
    base = a.scopri()
    fid = st.fonte(com["istat"], "halley_zf", base)
    sid = st.scansione_inizio(fid)
    nuovi = noti = fatti = aperti = doppioni = 0
    try:
        # via maestra: il CSV nativo da' i metadati senza scaricare nulla
        for tipo in ("determine", "delibere"):
            try:
                righe, url_csv = a.csv_atti(tipo, 2026)
            except Exception:
                continue
            for r in righe:
                ogg = next((v for k, v in r.items() if k and "ggett" in k), "") or ""
                dt = next((v for k, v in r.items() if k and k.strip().lower().startswith("data")), None)
                num = next((v for k, v in r.items() if k and "umero" in k), "") or ""
                fine = next((v for k, v in r.items() if k and "fine pubblicaz" in (k or "").lower()), None)
                url_virtuale = f"{base}#atto/{tipo}/{num}/{sha(ogg)[:12]}"
                did, nuovo = st.documento(fid, com["istat"], url_virtuale, sezione=tipo,
                                          titolo=ogg[:300], genere="SCHEDA",
                                          pubblicato_il=data_iso(dt),
                                          fine_pubblicazione=data_iso(fine))
                nuovi += nuovo; noti += (not nuovo)
            time.sleep(PAUSA)
        # bandi: qui la scadenza sta nel PDF, quindi serve aprire (dopo il triage)
        try:
            righe = a.elenco("bandi-di-gara/bandi-di-gara/elenco/sezione/attivi")
        except Exception:
            righe = []
        for r in righe[:6]:
            try:
                _campi, alleg, _ = a.scheda(r["dettaglio"])
            except Exception:
                continue
            titolo = max(r["celle"], key=len)[:300]
            for u in alleg[:6]:
                did, nuovo = st.documento(fid, com["istat"], u, sezione="bandi di gara",
                                          titolo=titolo, genere="FILE")
                nuovi += nuovo; noti += (not nuovo)
                if not nuovo:
                    continue
                ok, _m = triage(titolo, u)
                if not ok:
                    continue
                try:
                    d = a.documento(u); aperti += 1
                except Exception:
                    continue
                st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
                     (d["tipo"], d.get("pagine"), d.get("byte"), did))
                if registra_contenuto(st, did, d.get("testo", "")):
                    doppioni += 1
                else:
                    fatti += estrai_e_salva(st, did, d.get("testo", ""))
                time.sleep(PAUSA)
            time.sleep(PAUSA)
        st.scansione_fine(sid, "ok" if (nuovi or noti) else "vuoto", nuovi, noti, fatti)
    except Exception as e:
        st.scansione_fine(sid, "errore", nuovi, noti, fatti, f"{type(e).__name__}: {e}")
        raise
    return nuovi, noti, fatti, aperti, doppioni


def ingerisci_halley_eg(st, com, host):
    """Variante EG: albero sul dominio del comune, `en` e `SRL` per-comune."""
    a = AdattatoreHalleyEG(host)
    nodi = a.albero()
    fid = st.fonte(com["istat"], "halley_eg", a.base)
    sid = st.scansione_inizio(fid)
    nuovi = noti = fatti = aperti = doppioni = 0
    try:
        inter = {k: v for k, v in nodi.items() if INTERESSANTI.search(k)}
        for nome, url_sez in inter.items():
            # a) export CSV della sezione: indice, senza scadenza
            righe = a.csv_sezione(url_sez)
            for r in (righe or []):
                ogg = next((v for k, v in r.items()
                            if k and re.search(r"oggetto|titolo", k, re.I)), "") or ""
                if not ogg:
                    continue
                dt = next((v for k, v in r.items()
                           if k and "data_pubblicazione" in (k or "").lower()), None)
                url_virtuale = f"{url_sez}#csv/{sha(ogg)[:12]}"
                _did, nuovo = st.documento(fid, com["istat"], url_virtuale, sezione=nome,
                                           titolo=ogg[:300], genere="SCHEDA",
                                           pubblicato_il=data_iso(dt))
                nuovi += nuovo; noti += (not nuovo)
            # b) schede bando in HTML statico, con i PDF sotto
            try:
                schede, pdf_diretti = a.documenti(url_sez)
            except Exception:
                schede, pdf_diretti = [], []
            for u in schede[:8]:
                try:
                    testo, allegati = a.scheda(u)
                except Exception:
                    continue
                titolo = (testo[:200] or u)
                did, nuovo = st.documento(fid, com["istat"], u, sezione=nome,
                                          titolo=titolo, genere="SCHEDA")
                nuovi += nuovo; noti += (not nuovo)
                if nuovo:
                    # la scheda e' HTML: la scadenza puo' essere gia' qui
                    if not registra_contenuto(st, did, testo):
                        fatti += estrai_e_salva(st, did, testo, "regole/v1-html")
                for pa in (allegati + pdf_diretti)[:4]:
                    pid, nuovo_p = st.documento(fid, com["istat"], pa, sezione=nome,
                                                titolo=titolo[:300], genere="FILE",
                                                nome_file=pa.rsplit("/", 1)[-1][:120])
                    nuovi += nuovo_p; noti += (not nuovo_p)
                    if not nuovo_p:
                        continue
                    ok, _m = triage(titolo, pa)
                    if not ok:
                        continue
                    try:
                        raw, _h = _scarica(pa); aperti += 1
                    except Exception:
                        continue
                    d = _classifica(raw)
                    st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
                         (d["tipo"], d.get("pagine"), len(raw), pid))
                    if registra_contenuto(st, pid, d.get("testo", "")):
                        doppioni += 1
                    else:
                        fatti += estrai_e_salva(st, pid, d.get("testo", ""))
                    time.sleep(PAUSA)
                time.sleep(PAUSA)
            time.sleep(PAUSA)
        st.scansione_fine(sid, "ok" if (nuovi or noti) else "vuoto", nuovi, noti, fatti)
    except Exception as e:
        st.scansione_fine(sid, "errore", nuovi, noti, fatti, f"{type(e).__name__}: {e}")
        raise
    return nuovi, noti, fatti, aperti, doppioni


def ingerisci_municipium(st, com, host):
    """Municipium: API JSON pubblica. Niente HTML, niente encoding da indovinare.

    Attenzione: l'API NON pagina (50 news fisse). Si vede il flusso corrente,
    non l'archivio — coerente con la scelta di partire dal flusso.
    I bandi non hanno sezione propria: vivono come news, quindi il triage conta.
    """
    a = AdattatoreMunicipium(host)
    api = a.scopri()
    fid = st.fonte(com["istat"], "municipium", api)
    sid = st.scansione_inizio(fid)
    nuovi = noti = fatti = aperti = doppioni = 0
    try:
        for x in a.news():
            testo = testo_piano((x.get("content") or "") + " " + (x.get("excerpt") or ""))
            # NB: `url` dell'API punta all'host API (…-api.municipiumapp.it): per un
            # umano sembra un link rotto. Si ricostruisce la pagina PUBBLICA del comune.
            pubblico = (f"https://{host}/it/news/{x['slug']}" if x.get("slug")
                        else (x.get("url") or f"{api}/news/{x['id']}"))
            did, nuovo_d = st.documento(
                fid, com["istat"], pubblico,
                sezione="news", titolo=(x.get("title") or "")[:300], genere="SCHEDA",
                pubblicato_il=(x.get("published_at") or "")[:10] or None)
            nuovi += nuovo_d; noti += (not nuovo_d)
            if not nuovo_d:
                continue
            # la scadenza sta spesso gia' nel testo dell'API: nessun PDF da aprire
            if not registra_contenuto(st, did, testo):
                prima = fatti
                fatti += estrai_e_salva(st, did, testo, "regole/v1-api")
                trovata = fatti > prima
            else:
                doppioni += 1; trovata = False
            # solo se il testo non basta e il titolo promette, si guardano gli allegati
            ok, _m = triage(x.get("title"), "")
            if trovata or not ok:
                continue
            try:
                allegati = a.allegati(a.dettaglio(x["id"]))
            except Exception:
                continue
            for al in allegati[:3]:
                pid, nuovo_p = st.documento(fid, com["istat"], al["url"], sezione="news",
                                            titolo=(x.get("title") or "")[:300],
                                            genere="FILE", byte=al.get("byte"),
                                            nome_file=al["url"].rsplit("/", 1)[-1][:120])
                nuovi += nuovo_p; noti += (not nuovo_p)
                if not nuovo_p or (al.get("estensione") or "").lower() != "pdf":
                    continue
                try:
                    raw, _h = _scarica(al["url"]); aperti += 1
                except Exception:
                    continue
                d = _classifica(raw)
                st.q("UPDATE documento SET estrazione=?, pagine=? WHERE id=?",
                     (d["tipo"], d.get("pagine"), pid))
                if registra_contenuto(st, pid, d.get("testo", "")):
                    doppioni += 1
                else:
                    fatti += estrai_e_salva(st, pid, d.get("testo", ""))
                time.sleep(PAUSA)
            time.sleep(PAUSA)
        st.scansione_fine(sid, "ok" if (nuovi or noti) else "vuoto", nuovi, noti, fatti)
    except Exception as e:
        st.scansione_fine(sid, "errore", nuovi, noti, fatti, f"{type(e).__name__}: {e}")
        raise
    return nuovi, noti, fatti, aperti, doppioni


def ingerisci_novita(st, com, host):
    """Il flusso corrente del comune: avvisi ai cittadini.

    Vive sul sito pubblico, non in Amministrazione Trasparente — per questo
    finora era invisibile. E' dove stanno rimborsi farmaci, servizi scolastici,
    borse di studio: il pivot cittadini.
    """
    a = AdattatoreNovita(host)
    fid = st.fonte(com["istat"], "novita", a.base)
    sid = st.scansione_inizio(fid)
    nuovi = noti = fatti = aperti = doppioni = 0
    try:
        for url, _forma in a.elenco()[:20]:
            try:
                sch = a.scheda(url)
            except Exception:
                continue
            if not sch["titolo"]:
                continue
            did, nuovo_d = st.documento(fid, com["istat"], url, sezione="novita",
                                        titolo=sch["titolo"][:300], genere="SCHEDA",
                                        pubblicato_il=sch["data"])
            nuovi += nuovo_d; noti += (not nuovo_d)
            if not nuovo_d:
                continue
            # la scadenza sta spesso nel testo della pagina: nessun PDF da aprire
            if not registra_contenuto(st, did, sch["testo"]):
                fatti += estrai_e_salva(st, did, sch["testo"], "regole/v2-novita")
            else:
                doppioni += 1
            ok, _m = triage(sch["titolo"], "")
            if ok and sch["pdf"]:
                for u in sch["pdf"][:2]:
                    pid, nuovo_p = st.documento(fid, com["istat"], u, sezione="novita",
                                                titolo=sch["titolo"][:300], genere="FILE",
                                                nome_file=u.rsplit("/", 1)[-1][:120],
                                                pubblicato_il=sch["data"])
                    nuovi += nuovo_p; noti += (not nuovo_p)
                    if not nuovo_p:
                        continue
                    try:
                        raw, _h = _scarica(u); aperti += 1
                    except Exception:
                        continue
                    d = _classifica(raw)
                    st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
                         (d["tipo"], d.get("pagine"), len(raw), pid))
                    if registra_contenuto(st, pid, d.get("testo", "")):
                        doppioni += 1
                    else:
                        fatti += estrai_e_salva(st, pid, d.get("testo", ""))
                    time.sleep(PAUSA)
            time.sleep(0.6)
        st.scansione_fine(sid, "ok" if (nuovi or noti) else "vuoto", nuovi, noti, fatti)
    except Exception as e:
        st.scansione_fine(sid, "errore", nuovi, noti, fatti, f"{type(e).__name__}: {e}")
        raise
    return nuovi, noti, fatti, aperti, doppioni


def _scarica(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent":
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read(), dict(r.headers)


def _classifica(raw):
    if raw[:4] != b"%PDF":
        return {"tipo": "NON-PDF", "pagine": 0, "testo": ""}
    import fitz
    try:
        d = fitz.open(stream=raw, filetype="pdf")
    except Exception:
        return {"tipo": "ERRORE", "pagine": 0, "testo": ""}
    t = "\n".join(pg.get_text() for pg in d); n = len(d); d.close()
    cpp = len(t.strip()) / n if n else 0
    return {"tipo": "TESTO" if cpp > 200 else ("SCANSIONE" if cpp < 50 else "MISTO"),
            "pagine": n, "testo": t}


def normalizza_sito(sito):
    """Il campo `sito_istituzionale` dell'IPA non e' sempre un host nudo.

    Contiene a volte lo schema (`https://comune.x.it/`) e a volte anche un path
    (`egov.hseweb.it/bonefro/hh/`). Anteporre `https://` a cieca produce
    `https://https://…` e un falso "irraggiungibile": 8 comuni su 136 finivano
    cosi' fra i non rilevati, senza che il sito avesse nulla che non andasse.

    Ritorna (url_completo, host_nudo).
    """
    s = (sito or "").strip()
    if not s:
        return None, None
    if not re.match(r"https?://", s, re.I):
        s = "https://" + s
    s = s.rstrip("/")
    host = re.sub(r"^https?://", "", s, flags=re.I).split("/")[0]
    return s, host


def rileva_adattatore(host):
    """Sceglie l'adattatore leggendo la homepage.

    Regola d'ordine: se un comune espone SIA Halley `zf` SIA `EG` (succede,
    es. Agnone), si preferisce **zf** — il suo CSV ha oggetto, numero, ufficio e
    date di pubblicazione, quello EG ha tre colonne. Si sceglie per CAPACITA',
    non per ordine di scoperta.
    """
    import urllib.request
    url, host = normalizza_sito(host)
    if not url:
        return None, "campo sito vuoto"
    try:
        req = urllib.request.Request(url, headers={"User-Agent":
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            pag = r.read().decode("iso-8859-1", "replace")
    except Exception as e:
        return None, f"homepage irraggiungibile ({type(e).__name__})"
    import html as _h
    P = _h.unescape(pag)
    if re.search(r"[a-z0-9\-]+-api\.municipiumapp\.it", P, re.I):
        return "municipium", "API Municipium"
    if re.search(r"/[A-Za-z0-9_\-]+/zf/index\.php", P):
        return "halley_zf", "portale zf"
    if re.search(r"urbi/progs/urp/[A-Za-z0-9_]+\.sto\?DB_NAME=", P):
        return "urbi", "portale URBI"
    if re.search(r"EG\d*/[A-Z0-9_]+\.HBL", P):
        # Prima di accontentarsi di EG, tentare davvero zf: la preferenza vale
        # solo se la si mette alla prova (Agnone: 39 documenti via EG, 647 via zf).
        try:
            AdattatoreHalley(host).scopri()
            return "halley_zf", "zf trovato per sonda (preferito a EG)"
        except Exception:
            pass
        return "halley_eg", "programmi EG"
    # ultimo tentativo: l'albero EG sta spesso solo nella pagina trasparenza
    try:
        req = urllib.request.Request(
            f"https://{host}/amministrazione/trasparenza/trasparenza.html",
            headers={"User-Agent": "Mozilla/5.0 Chrome/120.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            P2 = _h.unescape(r.read().decode("iso-8859-1", "replace"))
        if re.search(r"/[A-Za-z0-9_\-]+/zf/index\.php", P2):
            return "halley_zf", "zf via trasparenza"
        if re.search(r"EG\d*/[A-Z0-9_]+\.HBL", P2):
            return "halley_eg", "EG via trasparenza"
    except Exception:
        pass
    return None, "nessun fornitore riconosciuto"


INGESTORI = {
    "urbi": lambda st, c, h: ingerisci_urbi(st, c, h),
    "halley_zf": lambda st, c, h: ingerisci_halley(st, c, h),
    "halley_eg": lambda st, c, h: ingerisci_halley_eg(st, c, h),
    "municipium": lambda st, c, h: ingerisci_municipium(st, c, h),
    "novita": lambda st, c, h: ingerisci_novita(st, c, h),
}


PROVA = [
    "www.comune.casacalenda.cb.it",
    "www.comune.colliavolturno.is.it",
    "www.comune.cercemaggiore.cb.it",
    "www.comune.campomarino.cb.it",
    "www.comune.agnone.is.it",        # Halley EG
    "comune.sanbiase.cb.it",          # Halley EG (delega all'Unione)
]


def carica_rilevamento():
    f = RADICE / "data" / "rilevamento.json"
    return json.loads(f.read_text()) if f.exists() else []


def main():
    tutti = "--tutti" in sys.argv
    st = Store()
    st.crea_schema()
    per_sito, tutti = carica_gazetteer()
    for c in tutti:
        st.comune(c["istat"], c["nome"], c["provincia"], c["sito"])
    st.commit()
    print(f"anagrafica: {len(tutti)} comuni\n" + "=" * 72)

    tot = {"nuovi": 0, "noti": 0, "fatti": 0, "aperti": 0, "doppioni": 0}
    if tutti:
        mappa = [e for e in carica_rilevamento() if e.get("adattatore")]
        lavoro = [(e["sito"], e["adattatore"], e["motivo"]) for e in mappa]
        print(f"modalita' TUTTI: {len(lavoro)} comuni con adattatore noto\n")
    else:
        lavoro = [(h, None, None) for h in PROVA]

    for host, ad_noto, perche_noto in lavoro:
        com = per_sito.get(normalizza(host))
        if not com:
            print(f"  {host}: non nel gazetteer"); continue
        if ad_noto:
            adattatore, perche = ad_noto, perche_noto
        else:
            adattatore, perche = rileva_adattatore(host)
        if not adattatore or adattatore not in INGESTORI:
            print(f"\n{com['nome']} ({com['istat']}) — SALTATO: {perche}")
            continue
        print(f"\n{com['nome']} ({com['istat']}) — {adattatore} ({perche})")
        try:
            _url, host_nudo = normalizza_sito(host)
            n, k, ft, ap, dp = INGESTORI[adattatore](st, com, host_nudo or host)
            st.commit()
            print(f"   documenti nuovi {n}, gia' noti {k} | aperti dopo triage {ap} | "
                  f"doppioni per contenuto {dp} | fatti {ft}")
            for key, val in zip(tot, (n, k, ft, ap, dp)):
                tot[key] += val
        except Exception as e:
            st.commit()
            print(f"   ERRORE {type(e).__name__}: {str(e)[:90]}")

    print("\n" + "=" * 72)
    print(f"TOTALE  documenti nuovi {tot['nuovi']} | noti {tot['noti']} | "
          f"aperti {tot['aperti']} | doppioni {tot['doppioni']} | fatti {tot['fatti']}")
    risparmio = 100 * (1 - tot["aperti"] / tot["nuovi"]) if tot["nuovi"] else 0
    print(f"        triage: aperti {tot['aperti']}/{tot['nuovi']} documenti "
          f"({risparmio:.0f}% di download risparmiati)")

    print("\n--- bandi_aperti ---")
    for r in st.q("SELECT comune,titolo,scadenza,confidenza FROM bandi_aperti "
                  "ORDER BY scadenza LIMIT 8").fetchall():
        print(f"   {r[2]}  {r[0]:<16} conf {r[3]:.2f}  {(r[1] or '')[:52]}")
    print("\n--- coda_revisione (prime 5 per priorita') ---")
    for r in st.q("SELECT comune,tipo,valore,confidenza,priorita FROM coda_revisione LIMIT 5").fetchall():
        print(f"   pri {r[4]:.2f}  {r[1]:<9} {r[2]:<12} conf {r[3]:.2f}  {r[0]}")
    print("\n--- salute_fonti ---")
    for r in st.q("SELECT comune,adattatore,ultimo_esito,documenti FROM salute_fonti "
                  "ORDER BY documenti DESC").fetchall():
        print(f"   {r[0]:<20} {r[1]:<10} {str(r[2]):<8} {r[3]:>4} documenti")
    st.commit()
    print(f"\nDatabase: data/molise.db")


if __name__ == "__main__":
    main()

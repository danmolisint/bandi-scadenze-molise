#!/usr/bin/env python3
"""
Strato di persistenza. Una sola fonte di verita' per lo schema: db/001_schema.sql
(PostgreSQL). Per girare in locale senza installare nulla, lo stesso DDL viene
tradotto in SQLite. Il codice applicativo non sa su quale dei due sta scrivendo.

Motivo: la scelta dell'hosting (Supabase / Postgres locale) non deve bloccare lo
sviluppo della pipeline, e non deve nemmeno costringere a riscriverla dopo.
"""
import re, os, sqlite3, hashlib, pathlib, datetime

RADICE = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = RADICE / "db" / "001_schema.sql"


def _ddl_sqlite(sql: str) -> str:
    """Traduce il DDL Postgres in SQLite. Le differenze sono poche e note."""
    s = sql
    s = re.sub(r"BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", s)
    s = re.sub(r"TIMESTAMPTZ", "TEXT", s)
    s = re.sub(r"JSONB", "TEXT", s)
    s = s.replace("::jsonb", "")
    s = re.sub(r"\bnow\(\)", "CURRENT_TIMESTAMP", s)
    s = re.sub(r"\bBOOLEAN\b", "INTEGER", s)
    s = re.sub(r"\btrue\b", "1", s)
    s = re.sub(r"\bNULLS LAST\b", "", s)          # non supportato ovunque
    return s


def sha(x: str) -> str:
    return hashlib.sha256(x.encode("utf-8", "replace")).hexdigest()


class Store:
    def __init__(self, percorso=None, dsn=None):
        if dsn:
            import psycopg                          # solo se davvero si usa PG
            self.tipo = "postgres"
            self.cx = psycopg.connect(dsn)
            self.ph = "%s"
        else:
            self.tipo = "sqlite"
            self.cx = sqlite3.connect(percorso or str(RADICE / "data" / "molise.db"))
            self.cx.execute("PRAGMA foreign_keys=ON")
            self.ph = "?"

    # ------------------------------------------------------------------ setup
    def crea_schema(self):
        sql = SCHEMA.read_text()
        if self.tipo == "sqlite":
            sql = _ddl_sqlite(sql)
        cur = self.cx.cursor()
        for grezzo in sql.split(";"):
            # Togliere le righe di commento, NON scartare lo statement che le
            # segue: ogni CREATE TABLE qui e' preceduto da un commento.
            stmt = "\n".join(r for r in grezzo.splitlines()
                             if not r.strip().startswith("--")).strip()
            if not stmt:
                continue
            try:
                cur.execute(stmt)
            except Exception as e:
                if "already exists" not in str(e).lower():
                    raise RuntimeError(f"DDL fallito:\n{stmt[:160]}\n{e}")
        self.cx.commit()

    def q(self, sql, args=()):
        sql = sql.replace("?", self.ph) if self.ph != "?" else sql
        cur = self.cx.cursor(); cur.execute(sql, args); return cur

    # -------------------------------------------------------------- anagrafica
    def comune(self, istat, nome, provincia, sito=None, popolazione=None):
        esiste = self.q("SELECT 1 FROM comune WHERE istat=?", (istat,)).fetchone()
        if not esiste:
            self.q("INSERT INTO comune(istat,nome,provincia,sito,popolazione) VALUES(?,?,?,?,?)",
                   (istat, nome, provincia, sito, popolazione))
        return istat

    def fonte(self, istat, adattatore, base_url, parametri="{}"):
        r = self.q("SELECT id FROM fonte WHERE comune_istat=? AND adattatore=?",
                   (istat, adattatore)).fetchone()
        if r:
            self.q("UPDATE fonte SET base_url=?, parametri=? WHERE id=?",
                   (base_url, parametri, r[0]))
            return r[0]
        cur = self.q("INSERT INTO fonte(comune_istat,adattatore,base_url,parametri) VALUES(?,?,?,?)",
                     (istat, adattatore, base_url, parametri))
        return cur.lastrowid

    # --------------------------------------------------------------- documenti
    def documento(self, fonte_id, istat, url, **kw):
        """Ritorna (id, nuovo?). Dedup per url_hash: e' lo stadio 2 della pipeline."""
        h = sha(url)
        r = self.q("SELECT id FROM documento WHERE url_hash=?", (h,)).fetchone()
        if r:
            self.q("UPDATE documento SET aggiornato_il=CURRENT_TIMESTAMP WHERE id=?", (r[0],))
            return r[0], False
        campi = dict(sezione=None, titolo=None, nome_file=None, genere=None,
                     estrazione=None, pagine=None, byte=None, contenuto_hash=None,
                     pubblicato_il=None, fine_pubblicazione=None)
        campi.update({k: v for k, v in kw.items() if k in campi})
        cur = self.q(
            """INSERT INTO documento(fonte_id,comune_istat,url,url_hash,contenuto_hash,
                 sezione,titolo,nome_file,genere,estrazione,pagine,byte,
                 pubblicato_il,fine_pubblicazione)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (fonte_id, istat, url, h, campi["contenuto_hash"], campi["sezione"],
             campi["titolo"], campi["nome_file"], campi["genere"], campi["estrazione"],
             campi["pagine"], campi["byte"], campi["pubblicato_il"],
             campi["fine_pubblicazione"]))
        return cur.lastrowid, True

    # ------------------------------------------------------------------- fatti
    DANNO = {"scadenza": 1.0, "importo": 0.6, "cig": 0.4, "ente": 0.3, "oggetto": 0.2}

    def fatto(self, documento_id, tipo, valore, estrattore, confidenza,
              contesto=None, valore_data=None, soglia_auto=0.80):
        """Il review gate vive qui: sopra soglia si pubblica, sotto si accoda.

        La priorita' di revisione e' `danno se sbagliato x incertezza`: una
        scadenza a bassa confidenza sale in cima, la descrizione di una sagra no.
        """
        # Dedup: per le scadenze conta la DATA, non la stringa — lo stesso termine
        # compare come "15.06.2025" e "15/06/2025" nello stesso documento.
        if tipo == "scadenza" and valore_data:
            gia = self.q("SELECT id FROM fatto WHERE documento_id=? AND tipo=? AND valore_data=?",
                         (documento_id, tipo, valore_data)).fetchone()
        else:
            gia = self.q("SELECT id FROM fatto WHERE documento_id=? AND tipo=? AND valore=?",
                         (documento_id, tipo, valore)).fetchone()
        if gia:
            return gia[0], False
        stato = "auto" if confidenza >= soglia_auto else "da_rivedere"
        priorita = self.DANNO.get(tipo, 0.3) * (1.0 - confidenza)
        cur = self.q(
            """INSERT INTO fatto(documento_id,tipo,valore,valore_data,estrattore,
                                 confidenza,contesto,stato,priorita)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (documento_id, tipo, valore, valore_data, estrattore, confidenza,
             (contesto or "")[:400], stato, priorita))
        return cur.lastrowid, True

    # ---------------------------------------------------------- osservabilita'
    def scansione_inizio(self, fonte_id):
        return self.q("INSERT INTO scansione(fonte_id) VALUES(?)", (fonte_id,)).lastrowid

    def scansione_fine(self, sid, esito, nuovi=0, noti=0, fatti=0, messaggio=None):
        self.q("""UPDATE scansione SET finita_il=CURRENT_TIMESTAMP, esito=?,
                    documenti_nuovi=?, documenti_noti=?, fatti_nuovi=?, messaggio=?
                  WHERE id=?""", (esito, nuovi, noti, fatti, messaggio, sid))
        r = self.q("SELECT fonte_id FROM scansione WHERE id=?", (sid,)).fetchone()
        if r and r[0]:
            self.q("UPDATE fonte SET ultima_scansione=CURRENT_TIMESTAMP, ultimo_esito=? WHERE id=?",
                   (esito, r[0]))

    def commit(self):
        self.cx.commit()

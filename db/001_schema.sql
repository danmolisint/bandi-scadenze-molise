-- Piattaforma Molise — schema iniziale (PostgreSQL)
--
-- Principi che lo schema fa rispettare, non solo documenta:
--  * PROVENANCE: nessun fatto senza il documento da cui viene, e nessun documento
--    senza l'URL della fonte. Vincoli NOT NULL + FK, non convenzioni.
--  * GDPR (Sez. 7 del design): NON si ospita il documento grezzo. Si salvano
--    metadati, hash e URL. Del testo resta solo il breve contesto che giustifica
--    un fatto estratto — mai il documento intero.
--  * DECADIMENTO (Sez. 8): ogni fatto ha una validita'. Le viste pubbliche
--    filtrano da sole cio' che e' scaduto o non piu' verificato.

-- ---------------------------------------------------------------- anagrafica
CREATE TABLE comune (
    istat            TEXT PRIMARY KEY,               -- codice ISTAT, 6 cifre
    nome             TEXT NOT NULL,
    provincia        TEXT NOT NULL CHECK (provincia IN ('CB','IS')),
    sito             TEXT,
    popolazione      INTEGER,
    creato_il        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Una fonte = un adattatore puntato su un comune.
-- NB: il fornitore dell'ALBO non coincide col CMS del sito pubblico
-- (13 comuni molisani sono WordPress in facciata e Halley sotto).
CREATE TABLE fonte (
    id               BIGSERIAL PRIMARY KEY,
    comune_istat     TEXT NOT NULL REFERENCES comune(istat) ON DELETE CASCADE,
    adattatore       TEXT NOT NULL CHECK (adattatore IN ('urbi','halley_zf','halley_eg','municipium','novita','traspare','hseweb')),
    base_url         TEXT NOT NULL,
    parametri        JSONB NOT NULL DEFAULT '{}'::jsonb,   -- es. {"db_name":"n1200318"}
    attiva           BOOLEAN NOT NULL DEFAULT true,
    ultima_scansione TIMESTAMPTZ,
    ultimo_esito     TEXT,
    UNIQUE (comune_istat, adattatore)
);

-- ---------------------------------------------------------------- documenti
CREATE TABLE documento (
    id               BIGSERIAL PRIMARY KEY,
    fonte_id         BIGINT NOT NULL REFERENCES fonte(id) ON DELETE CASCADE,
    comune_istat     TEXT NOT NULL REFERENCES comune(istat),

    -- provenance: obbligatoria per costruzione
    url              TEXT NOT NULL,
    url_hash         TEXT NOT NULL UNIQUE,           -- dedup stabile
    contenuto_hash   TEXT,                           -- cambia solo se il file cambia

    sezione          TEXT,
    titolo           TEXT,
    nome_file        TEXT,
    genere           TEXT CHECK (genere IN ('FILE','SCHEDA','ESTERNO')),

    -- esito dell'estrazione, non il contenuto
    estrazione       TEXT CHECK (estrazione IN ('TESTO','SCANSIONE','MISTO','NON-PDF','ERRORE')),
    pagine           INTEGER,
    byte             INTEGER,

    pubblicato_il    DATE,
    fine_pubblicazione DATE,                         -- termine legale dell'albo (~15gg)

    visto_il         TIMESTAMPTZ NOT NULL DEFAULT now(),
    aggiornato_il    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_documento_comune   ON documento(comune_istat);
CREATE INDEX idx_documento_pubbl    ON documento(pubblicato_il DESC);
CREATE INDEX idx_documento_fine     ON documento(fine_pubblicazione);

-- ---------------------------------------------------------------- fatti
-- Un fatto e' un'affermazione estratta, sempre riconducibile a un documento.
CREATE TABLE fatto (
    id               BIGSERIAL PRIMARY KEY,
    documento_id     BIGINT NOT NULL REFERENCES documento(id) ON DELETE CASCADE,
    tipo             TEXT NOT NULL CHECK (tipo IN ('scadenza','importo','cig','ente','oggetto')),
    valore           TEXT NOT NULL,
    valore_data      DATE,                            -- valorizzato se tipo='scadenza'

    -- come lo sappiamo
    estrattore       TEXT NOT NULL,                   -- es. 'regole/v1'
    confidenza       REAL NOT NULL CHECK (confidenza BETWEEN 0 AND 1),
    contesto         TEXT,                            -- breve estratto, MAI il documento intero

    -- review gate
    stato            TEXT NOT NULL DEFAULT 'da_rivedere'
                     CHECK (stato IN ('auto','da_rivedere','confermato','scartato')),
    priorita         REAL,                            -- danno se sbagliato x incertezza
    rivisto_il       TIMESTAMPTZ,

    estratto_il      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (documento_id, tipo, valore)
);
CREATE INDEX idx_fatto_stato    ON fatto(stato, priorita DESC);
CREATE INDEX idx_fatto_scadenza ON fatto(valore_data) WHERE tipo = 'scadenza';

-- ---------------------------------------------------------------- osservabilita'
-- Serve a distinguere "vuoto" da "rotto": un comune senza bandi NON e' un errore.
CREATE TABLE scansione (
    id               BIGSERIAL PRIMARY KEY,
    fonte_id         BIGINT REFERENCES fonte(id) ON DELETE SET NULL,
    iniziata_il      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finita_il        TIMESTAMPTZ,
    esito            TEXT CHECK (esito IN ('ok','vuoto','errore')),
    documenti_nuovi  INTEGER NOT NULL DEFAULT 0,
    documenti_noti   INTEGER NOT NULL DEFAULT 0,
    fatti_nuovi      INTEGER NOT NULL DEFAULT 0,
    messaggio        TEXT
);
CREATE INDEX idx_scansione_fonte ON scansione(fonte_id, iniziata_il DESC);

-- ---------------------------------------------------------------- viste
-- Il decadimento e' applicato QUI: la vista pubblica non puo' mostrare scaduti.
CREATE VIEW bandi_aperti AS
SELECT c.nome AS comune, c.provincia, d.titolo, d.sezione,
       f.valore_data AS scadenza, d.url AS fonte_url, f.confidenza, d.id AS documento_id
FROM fatto f
JOIN documento d ON d.id = f.documento_id
JOIN comune   c ON c.istat = d.comune_istat
WHERE f.tipo = 'scadenza'
  AND f.stato IN ('auto','confermato')
  AND f.valore_data >= CURRENT_DATE;

-- Coda di revisione, gia' ordinata per priorita'.
CREATE VIEW coda_revisione AS
SELECT f.id, c.nome AS comune, d.titolo, f.tipo, f.valore, f.confidenza,
       f.priorita, d.url AS fonte_url
FROM fatto f
JOIN documento d ON d.id = f.documento_id
JOIN comune   c ON c.istat = d.comune_istat
WHERE f.stato = 'da_rivedere'
ORDER BY f.priorita DESC NULLS LAST, f.estratto_il;

-- Salute delle fonti: quali tacciono da troppo tempo.
CREATE VIEW salute_fonti AS
SELECT c.nome AS comune, fo.adattatore, fo.attiva, fo.ultima_scansione, fo.ultimo_esito,
       (SELECT count(*) FROM documento d WHERE d.fonte_id = fo.id) AS documenti
FROM fonte fo JOIN comune c ON c.istat = fo.comune_istat;

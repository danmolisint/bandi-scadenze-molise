# Migrare su Supabase — 3 minuti

Il database locale (`data/molise.db`, SQLite) è di sviluppo. Questi file lo
portano su Postgres senza che nessuno debba condividere credenziali.

## Percorso consigliato

Nel nuovo progetto Supabase → **SQL Editor** → incolla ed esegui, in ordine:

1. **`001_schema.sql`** (6 KB) — tabelle, vincoli, viste
2. **`002a_comuni.sql`** (9 KB) — i 136 comuni con codice ISTAT

Fatto. Poi la pipeline ricarica i documenti da sola.

## Perché solo il gazetteer

Dei dati locali, **l'unico che non si rigenera è il gazetteer**: è costruito
incrociando l'elenco ufficiale ISTAT col censimento dei siti comunali, ed è
l'investimento con più ritorno del progetto. Documenti e fatti si riottengono
rilanciando l'ingestione — e conviene, perché ripartono freschi.

Se invece vuoi lo stato esatto di oggi, c'è **`002_dati.sql`** (775 KB, 1.838
documenti). È idempotente (`ON CONFLICT DO NOTHING`), ma incollare 775 KB
nell'editor web è scomodo: meglio `psql` o `supabase db push`.

## Far scrivere la pipeline su Postgres

`pipeline/store.py` parla già entrambi i dialetti. Serve solo il driver:

```
pip3 install psycopg[binary]
```

poi, da Python:

```python
from store import Store
st = Store(dsn="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres")
```

La connection string sta in **Project Settings → Database → Connection string**.
⚠️ Non committarla: va in una variabile d'ambiente, non nel codice.

## Se vuoi che io gestisca il progetto direttamente

Il connettore Supabase di Claude Code è legato a un token per account. Per
puntarlo al nuovo progetto serve aggiungere un Personal Access Token del nuovo
account alla configurazione MCP e riavviare la sessione. Finché non succede,
posso preparare le migrazioni ma non applicarle.

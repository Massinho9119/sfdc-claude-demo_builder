# Pacchetti demo per industry

Ogni demo Tableau Next è una cartella `industries/<industry>/<use_case>/` con due file:

| File | Contenuto | Righe tipiche |
|---|---|---|
| `demo.yaml` | tabelle, campi con descrizioni, metriche, viz, dashboard, Concierge | 200–300 |
| `generator.py` | `generate(ctx)` → un DataFrame per tabella, con il segnale di business | 60–120 |
| `story.md` | la storia da raccontare al cliente, con i numeri verificati sui dati | 50–80 |

Il modo più semplice per caricare una demo pronta è il comando **`/demo`** in Claude Code.

Le chiamate API stanno tutte nella libreria `tableau_next_builder/`. Un pacchetto non contiene mai codice API.

## Comandi

```bash
python build_demo.py --list                                   # pacchetti disponibili
python build_demo.py industries/fins/wealth_advisor_fsc --validate # controlli offline, nessuna org
python build_demo.py industries/fins/wealth_advisor_fsc --dry-run  # build simulata, payload in out/
python build_demo.py industries/fins/wealth_advisor_fsc            # build reale
python build_demo.py industries/fins/wealth_advisor_fsc --company "Banca Rossi" --slug rossi
python build_demo.py industries/fins/wealth_advisor_fsc --from-phase 7   # riprende dopo un errore
```

Su Windows il Python del progetto è `.venv\Scripts\python` (es. `.venv\Scripts\python build_demo.py --list`).

## Org collegata con la Salesforce CLI (senza Connected App)

Se l'org è già collegata alla CLI (`sf org list` la mostra), basta questa voce in `next_orgs.json`:

```json
{ "orgs": { "ClaudeOrg": { "sf_alias": "ClaudeOrg", "ingestion": "crm" } } }
```

- `sf_alias`: login e token arrivano dalla CLI, nessun refresh token o secret su file.
- `ingestion: crm`: i dati entrano in Data Cloud tramite oggetti custom Salesforce invece che con
  l'Ingestion API (che richiede una Connected App con scope `cdp_*`). Le fasi 2–5 diventano:
  deploy oggetti `<slug>_<Oggetto>__c` + permission set `TNB_<workspace>` → caricamento Bulk API
  (upsert sulla chiave, rilanciabile) → data stream dal connettore CRM di Data Cloud → attesa sync.
  Le fasi 6–11 (modello, metriche, viz, dashboard) sono identiche.
- I campi nel DLO si chiamano `<campo>_c__c` (non `<campo>__c`): il builder lo gestisce da solo.

Rimozione di una demo (dashboard, viz, modello, workspace, stream e DLO):

```bash
python build_demo.py industries/fins/wealth_advisor_fsc --org ClaudeOrg --teardown
python build_demo.py industries/fins/wealth_advisor_fsc --org ClaudeOrg --teardown --purge-crm   # anche oggetti CRM
```

Gli oggetti CRM restano di default e la build successiva li riusa. Un oggetto custom eliminato
resta 15 giorni nel cestino e ne blocca il nome: usa `--purge-crm` solo per demo da non ricostruire.

## Creare una nuova industry

1. Copia il pacchetto più simile (copia la cartella `industries/fins/wealth_advisor_fsc industries/ins/claims`).
2. Riscrivi `demo.yaml` e `generator.py` per la nuova storia.
3. `--validate` finché non ci sono errori, poi `--dry-run`, poi la build reale.

## Riferimento `demo.yaml`

### `demo`
`company`, `use_case`, `persona`, `industry` (FINS, HLTH, RETL, MFTR, SAAS, …), `story` sono obbligatori.
Facoltativi: `slug` (prefisso Data Cloud, max 15, calcolato dal nome), `history_months` (24),
`signal: {onset_months: -6, duration_months: 6}`, `seed` (42).
Nei testi si possono usare `{company}`, `{use_case}`, `{persona}`: vengono sostituiti alla build, anche con `--company`.

### `tables`
Una chiave per tabella (es. `fact`, `clients`). **Il primo campo è la chiave primaria.**

```yaml
fact:
  object: Fact_Claims            # oggetto Data Cloud → <slug>_Fact_Claims
  label: Claims                  # nome della tabella nel semantic model
  description: "..."
  fields:
    claim_id: {type: Text}                       # solo caricato, non nel modello
    date:
      type: Date
      dimension: {label: Date, description: "..."}
    claim_amount:
      type: Number
      measure: {label: Claim Amount, description: "...", decimals: 2, direction: Up}
```

- `type`: `Text`, `Number`, `Date`. I nomi dei campi sono in snake_case minuscolo.
- `dimension`: `label`, `description`, e facoltativi `visible` (true), `sort`, `display`.
- `measure`: `label`, `description`, e facoltativi `decimals` (2), `direction` (`Up`/`Down`).
- **Metti sempre le descrizioni tra virgolette.** In YAML una virgola dentro `{...}` tronca il testo.
- `record_id: {label: CRM Id}` (facoltativo, solo ingestion `crm`): espone l'Id Salesforce del record
  come dimensione. Serve ai link verso il CRM e al pulsante "crea task" della tabella operativa.
- I flag 0/1 usati per i tassi vogliono `decimals: 4`, altrimenti AVG viene mostrato come 0.
- `name_field` (facoltativo): campo usato come nome del record nel CRM. Default: il primo campo Text che
  finisce in `_name`. Senza, il record si chiama "R-0000001". Per tabelle senza un nome naturale aggiungi
  un campo solo caricato (es. `goal_name: {type: Text}`).
- `label_singular` e `icon` (facoltativi): etichetta singolare dell'oggetto e icona della scheda
  (valori del selettore "Tab Style", es. `"Custom16: Bank"`, `"Custom15: People"`).

### `crm_app` (solo ingestion `crm`)
I dati vivono in un'**app Lightning** dell'org, poi passano in Data Cloud. È automatico, la sezione serve
solo a personalizzare:

```yaml
crm_app:
  label: Acme Wealth          # nome dell'app (default: {company})
  color: "#0B5CAB"            # colore della barra
  tabs: [clients, accounts]   # default: tabelle con un campo nome, escluso il fatto
  # enabled: false            # per non creare l'app
```

**Oggetti standard dell'org** (per le anagrafiche: clienti, aziende, strutture):

```yaml
clients:
  object: Client
  crm_object: PersonAccount        # oppure Account
  crm_fields: {client_name: Name, first_name: FirstName, last_name: LastName, email: PersonEmail}
```

- I campi in `crm_fields` usano i campi standard; gli altri diventano `Account.<slug>_<campo>__c`.
- Ogni record riceve l'etichetta `TNB_Demo__c = <workspace>`. Il semantic model filtra su
  quell'etichetta, quindi dashboard e Concierge vedono solo i record della demo. Gli altri record
  dell'org restano dove sono.
- Data Cloud ammette **un solo stream per oggetto CRM**: la build riusa quello dell'org (es.
  `Account_Home`), aggiungendo i campi della demo.
- La rimozione (`--purge-crm`) cancella solo i record con l'etichetta della demo e i campi aggiunti,
  mai l'oggetto standard né gli altri record.

**Scheda laterale stile Customer 360** (`profile_card`): pagina con barra sinistra fissa, componente
LWC generato per la demo (nessun codice da scrivere):

```yaml
crm_app:
  profile_card:
    table: clients
    subtitle: [segment, city]
    sections:
      - items: [{field: email, label: Email, icon: email}, {field: birthdate, label: Age, icon: user, format: age}]
      - bars: [{field: churn_risk_score, label: Churn Risk, max: 100, format: percent}]
```

Formati: `text`, `date`, `age`, `currency`, `percent`. Icone: nomi `utility:` di SLDS senza prefisso.

Per ogni demo la build crea: un lookup per ogni relazione verso una chiave primaria (liste correlate),
schede e pagine record (Dynamic Forms, intestazione, liste correlate, attività), l'app `TNB_<workspace>`
con le pagine come default. I link `{{record_url:<tabella>}}` aprono il record **dentro l'app**.

### `model`
- `time_dimension.field`: il campo data del fatto (es. `fact.date`). Alla build diventa una
  dimensione "spostata": l'ultimo mese di dati coincide sempre con il mese corrente.
- `relationships`: coppie `[fact.client_id, clients.client_id]`.
- `business_preferences`: frasi che istruiscono Concierge su sinonimi, soglie e periodi di default.

### `metrics`
| `kind` | Quando | Come si scrive |
|---|---|---|
| `snapped` | saldi a una data (AUM, giacenze, organico) | `field: fact.aum` oppure `value: 1` per i conteggi |
| `flow` | quantità nel periodo (ricavi, ordini, sinistri) | `field: fact.revenue` |
| `average` | media di riga | `field: fact.score` |
| `rate` | rapporti tra aggregati (churn, conversione) | `expression: "AVG({fact.churn_flag})"` |

Aggregazioni, livello e coerenza metrica/campo calcolato sono derivati dal `kind`: non vanno scritti a mano.
Altri campi: `label`, `description`, `data_type` (Number/Currency/Percentage), `decimals`, `direction`,
`noun: [singolare, plurale]`, `concierge_note`, e le dimensioni (ereditate da `metric_defaults`).

### `visualizations`
- `chart: trend` disegna una linea sul tempo; `chart: bar` una misura per categoria (`by:`).
- `chart: template` + `template: visualizations/<file>.json`: grafico rifinito a mano in Tableau Next
  (colori, etichette, ciambelle, tabelle con link) ed esportato dall'org. Nel JSON i nomi dell'org sono
  segnaposto: `{{name}}`, `{{label}}`, `{{model}}`, `{{workspace}}`, `{{sdo:<tabella>}}`,
  `{{fld:<tabella>.<campo>}}` (`<campo>` = `@record_id` per l'Id CRM), `{{record_url:<tabella>}}`.
  Esempi in `fins/wealth_advisor_fsc/visualizations/` (churn per segmento, ciambella, tabella clienti).
- La misura è `metric: <chiave>` (non `rate`) oppure `measure: {field: fact.x, agg: Avg}`.
- Le metriche `rate` non si usano mai nelle viz, perché rompono il grafico e Concierge. Il validatore lo blocca.

### `dashboard` e `concierge`
`tiles` (fino a 6 metriche), `date_filter`, `questions` (8–10) e `bonus_question`.

Con `layout: sections` (esempio completo in `fins/wealth_advisor_fsc/demo.yaml`) la dashboard ha, dall'alto:
header (`logo`: PNG nel pacchetto, `title` al centro, `welcome` a destra) → barra filtri
(`date_filter` + `filters`: dimensioni non già usate dai grafici) → metriche in una riga
(`tiles`, `tile_height`, trendline sì e insight no) → `visualizations` affiancate (un clic filtra il resto)
→ `table`: tabella operativa con `title`, `hint` e `button` (`text`, `table`, `name_field`) che lancia
un Flow "crea task" sul record selezionato. Logo, Flow e attività sull'oggetto vengono rilasciati con gli
oggetti CRM (fase 2). `date_filter.operator` accetta anche periodi di calendario (`CurrentYearToDate`, …).

### `goals`
Goal e soglie delle metriche, creati via API sull'anno solare della build:
`{metric, operator: GreaterThan|LessThan, value, thresholds: [{name, operator, value, color}]}`.
Valori grezzi (`0.02` = 2%); per le metriche `flow` il goal è sul periodo intero (es. 12 × il mensile).
I goal compaiono nei riquadri solo se il filtro data della dashboard è un periodo di calendario.

## Riferimento `generator.py`

```python
def generate(ctx):
    rnd = ctx.rng                      # numpy.random già inizializzato con il seed
    for d in ctx.months:               # primo giorno di ogni mese (anche ctx.days)
        ramp = ctx.signal_ramp(d)      # 0 prima del segnale → 1 a pieno effetto
        cal = ctx.calendar_columns(d)  # month_key, year, quarter, month_name
        ...
    return {"fact": df_fact, "clients": df_clients}
```

Le colonne restituite devono coincidere con i campi di `demo.yaml`. Il validatore controlla anche
che le chiavi siano univoche, che le relazioni non abbiano orfani e che il segnale sia visibile nei dati.

# Tableau Demo Builder

Costruisce demo Tableau Next complete e realistiche per qualsiasi settore, senza scrivere codice:
dati sintetici con un segnale di business costruito ad arte, caricamento in Data Cloud, semantic model,
metriche, visualizzazioni, dashboard e domande per Concierge, più la **storia da raccontare** al cliente.

| Demo pronta | Settore | Persona | Storia |
|---|---|---|---|
| `industries/fins/wealth_advisor_fsc` | Financial Services | Head of Wealth Advisory | Clienti High Net Worth che chiudono un prodotto dopo l'altro e se ne vanno (dati in stile Financial Services Cloud, app CRM con scheda cliente) |
| `industries/hlth/ed_operations` | Healthcare | Hospital Operations Director | Attese in pronto soccorso in aumento: la causa è il riassetto dei letti |
| `industries/retl/regional_retail_director` | Retail | Regional Retail Director | Negozi urbani in calo e scorte nel posto sbagliato |

Per una demo **nuova** (altro settore o cliente) usa in Claude Code il comando `/build-next-demo`.

Come è fatto il progetto (VS Code + Claude Code + Salesforce CLI, l'org SDO, le app Salesforce usate e cosa
crea una demo): **[ARCHITETTURA.md](ARCHITETTURA.md)**.

---

## Installare e usare questa cartella su un nuovo PC

Le demo Tableau Next si caricano con la procedura guidata in Claude Code: login tramite **Salesforce CLI**,
nessuna Connected App, nessun file di credenziali.

### 1. Programmi da installare (una volta sola)

| Programma | Per cosa | Verifica |
|---|---|---|
| **Python 3.11+** | esegue il builder delle demo | `py --version` |
| **Salesforce CLI** | login all'org e caricamento dati | `sf --version` |
| **VS Code + estensione Claude Code** | procedura guidata | icona Claude nella barra di VS Code |

### 2. Copiare la cartella

Copia la cartella **senza** questi elementi (sono legati alla singola macchina):

- `.venv/`: ambiente Python, va ricreato su ogni PC (lo fa Claude in automatico al primo avvio)
- `.build_state/` e `out/`: file temporanei delle build
- `.claude/settings.local.json`: permessi locali di Claude Code

Se la cartella arriva tramite OneDrive, cancella `.venv/` sul nuovo PC prima di partire.

> ⚠️ In VS Code apri la cartella che contiene `CLAUDE.md` e `build_demo.py` (la cartella principale del
> progetto, `sfdc-claude-demo_builder`). Aprendo una cartella diversa Claude non trova le istruzioni né il
> comando `/demo`.

### 3. Collegare l'org Salesforce

```powershell
sf org login web --alias ClaudeOrg
```

Si apre il browser: login con l'utente dell'org e conferma. L'alias è libero (es. `DemoOrg`).

### 4. Avviare

Apri la cartella in VS Code, apri Claude Code e scrivi **"ciao"** (oppure lancia `/demo`). Claude:

1. prepara l'ambiente Python, se manca;
2. verifica a quale org sei collegato e **chiede conferma** che sia quella giusta;
3. chiede **quale demo** caricare (e ti dice quali sono già presenti nell'org);
4. carica la demo (15–20 minuti) e ti consegna il link e la **storia da raccontare** (`industries/<pacchetto>/story.md`).

Prima di presentare: attiva **Analytics Agent Readiness** nel semantic model (Data 360 → Semantic Model →
AI Optimization), altrimenti Concierge non risponde.

### Requisiti dell'org (se non è ClaudeOrg)

1. **Data Cloud** e **Tableau Next** attivi.
2. **Connettore Salesforce CRM** configurato in Data Cloud (di solito "Home", creato all'attivazione di Data Cloud).
3. Utente **amministratore**: la build crea oggetti custom `<slug>_<Oggetto>__c` e un permission set `TNB_<workspace>`.

Se manca qualcosa la build si ferma con un messaggio che indica cosa.

### Comandi utili (senza Claude)

```powershell
.venv\Scripts\python build_demo.py --list                                               # demo disponibili
.venv\Scripts\python build_demo.py industries/hlth/ed_operations --validate             # controllo offline
.venv\Scripts\python build_demo.py industries/hlth/ed_operations --org ClaudeOrg        # carica la demo
.venv\Scripts\python build_demo.py industries/hlth/ed_operations --org ClaudeOrg --teardown   # la rimuove
.venv\Scripts\python build_demo.py --check --org ClaudeOrg                              # l'org è pronta? (sola lettura)
.venv\Scripts\python build_demo.py industries/fins/wealth_advisor_fsc --check --org ClaudeOrg  # + requisiti della demo e Concierge
.venv\Scripts\python build_demo.py industries/fins/wealth_advisor_fsc --reset --org ClaudeOrg  # cancella i task di prova
```

- **`--check`** controlla in pochi secondi, senza modificare niente: utente amministratore, Data Cloud, connettore
  CRM, Tableau Next, agente Concierge. Con un pacchetto controlla anche i requisiti della demo (Person Account,
  foto) e se Concierge è pronto (**Analytics Agent Readiness**).
- **`--reset`** cancella i task creati provando il pulsante *Create Follow-up Task*, solo sui record della demo.
  Prima mostra l'elenco e chiede conferma.

Il file `next_orgs.json` contiene solo alias e modalità di caricamento
(`{"sf_alias": "ClaudeOrg", "ingestion": "crm"}`), nessuna credenziale: se manca, Claude lo ricrea dopo la
conferma dell'org. Dettagli tecnici: `industries/README.md`.

> Testato su Windows 11.

---

## Test

| Livello | Comando | Tempo | Tocca l'org? |
|---|---|---|---|
| **1. Tutto offline** | `.venv\Scripts\python tests\run_all.py` | ~15 s | No |
| **2. Una demo offline** | `.venv\Scripts\python build_demo.py <pacchetto> --validate` (poi `--dry-run`) | ~2 s | No |
| **3. Prova reale** | `build_demo.py <pacchetto> --org <alias>`, controllo nell'org, poi `--teardown` | ~20 min | Sì |
| **4. Procedura guidata** | Nuova sessione Claude Code nella cartella, scrivi "ciao" | ~20 min | Sì, dopo conferma |

Il livello 1 va lanciato dopo ogni modifica alla cartella: se tutto è ✅, la libreria e le demo sono coerenti.
I livelli 3 e 4 verificano anche l'org (permessi, connettore Data Cloud, versioni API).

---

## Problemi comuni

| Problema | Cosa fare |
|---|---|
| Claude non propone la procedura né il comando `/demo` | Hai aperto la cartella sbagliata: apri quella che contiene `CLAUDE.md` |
| `sf` non riconosciuto | Installa la Salesforce CLI e riapri VS Code |
| "Org non raggiungibile" | Rifai il login: `sf org login web --alias <NomeOrg>` |
| La build si interrompe a una fase | Leggi il messaggio, correggi e riprendi con `--from-phase <n>` (Claude lo fa da solo) |
| La sincronizzazione Data Cloud dura molto | È normale fino a 15 minuti: la build aspetta da sola |
| Concierge non risponde | Attiva **Analytics Agent Readiness** nel semantic model |
| `ModuleNotFoundError` | Cancella `.venv/` e chiedi a Claude di ricrearlo (o `pip install -r requirements.txt`) |

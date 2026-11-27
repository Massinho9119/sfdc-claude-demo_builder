# Architettura del Tableau Demo Builder

Come è fatto il progetto: gli strumenti sul PC, l'org Salesforce e cosa viene creato quando si carica una
demo. Per installare e usare la cartella vedi il [README](README.md); per scrivere un pacchetto demo vedi
[industries/README.md](industries/README.md).

---

## 1. Il quadro d'insieme

```mermaid
flowchart LR
    subgraph PC["💻 PC del Solutions Engineer"]
        VS["VS Code"]
        CC["Claude Code<br/>(estensione di VS Code)"]
        REPO["Cartella del progetto<br/>CLAUDE.md · /demo · /build-next-demo<br/>pacchetti in industries/"]
        PY["build_demo.py<br/>+ libreria tableau_next_builder<br/>(Python)"]
        SF["Salesforce CLI (sf)"]
        VS --- CC
        CC -- "legge le istruzioni" --> REPO
        CC -- "lancia" --> PY
        CC -- "verifica l'org" --> SF
        PY -- "chiede il token<br/>e fa il deploy" --> SF
    end

    subgraph ORG["☁️ Org Salesforce (SDO)"]
        CRM["CRM<br/>oggetti, record, app Lightning, Flow"]
        DC["Data Cloud / Data 360<br/>data stream e DLO"]
        TN["Tableau Next<br/>semantic model, metriche,<br/>viz, dashboard"]
        AG["Agentforce<br/>Tableau Next Concierge"]
        CRM -- "connettore CRM" --> DC
        DC --> TN
        TN --> AG
    end

    SF -- "login web (OAuth)" --> ORG
    PY -- "REST API<br/>con il token della CLI" --> ORG
```

**In breve:** l'utente parla con Claude in VS Code. Claude segue le istruzioni del progetto
(`CLAUDE.md` e i comandi `/demo` e `/build-next-demo`) e lancia `build_demo.py`. Lo script usa la Salesforce CLI
per entrare nell'org: non servono Connected App né password salvate. Poi crea tutto nell'org attraverso le
API Salesforce.

---

## 2. I componenti sul PC

| Componente | Ruolo | Dove |
|---|---|---|
| **VS Code** | L'ambiente in cui si lavora | installato sul PC |
| **Claude Code** | L'assistente: segue la procedura guidata, lancia gli script, legge gli errori e li corregge | estensione di VS Code |
| **CLAUDE.md** | Le regole del progetto per Claude: lingua, procedura di avvio, convenzioni | cartella principale |
| **Comando `/demo`** | Procedura guidata: verifica l'org → scegli la demo → caricala → racconta la storia | `.claude/commands/demo.md` |
| **Comando `/build-next-demo`** | Procedura per creare una demo **nuova** (settore, persona, storia, dati) | `.claude/commands/build-next-demo.md` |
| **Salesforce CLI (`sf`)** | Login all'org, token di accesso, deploy dei metadati, caricamento dei dati | installata sul PC |
| **Python + `.venv`** | Esegue il builder (librerie: pandas, numpy, requests, pyyaml) | `.venv/`, `requirements.txt` |
| **`build_demo.py`** | Il comando che carica, valida o rimuove una demo | cartella principale |
| **`tableau_next_builder/`** | La libreria: tutte le chiamate API stanno qui | cartella `tableau_next_builder/` |
| **Pacchetti demo** | Una cartella per demo: `demo.yaml` (cosa creare), `generator.py` (i dati), `story.md` (cosa raccontare) | `industries/<settore>/<caso>/` |
| **`next_orgs.json`** | Elenco delle org collegate: solo l'alias della CLI e la modalità di caricamento, nessuna credenziale | cartella principale (non in git) |
| **`.build_state/`** | Lo stato di ogni build, per riprendere da una fase interrotta | non in git |

### I moduli della libreria

| Modulo | Cosa fa |
|---|---|
| `spec.py` | Legge e controlla `demo.yaml` |
| `datagen.py` | Lancia `generator.py` del pacchetto e prepara i dati |
| `validate.py` | Controlli offline: dati, segnale di business, regole sulle metriche |
| `sfcli.py`, `client.py`, `config.py`, `api_versions.py` | Accesso all'org tramite la CLI e versioni delle API (un solo punto da aggiornare) |
| `crm.py`, `crm_app.py` | Oggetti CRM, permessi, caricamento record, app Lightning, scheda cliente, Flow |
| `datacloud.py` | Data stream e DLO in Data Cloud |
| `semantic.py` | Semantic model, relazioni, campi calcolati, metriche, goal, business preferences |
| `viz.py`, `dashboard.py` | Visualizzazioni e dashboard |
| `guide.py` | La guida della demo generata a fine build |
| `teardown.py` | Rimozione della demo |
| `orgtools.py` | Controllo dell'org prima di caricare (`--check`, sola lettura) e reset dei task di prova (`--reset`) |
| `builder.py` | Mette in fila le 11 fasi della build |
| `fake_api.py` | Un'org finta, usata da `--dry-run` e dai test |
| `ui.py` | Messaggi a schermo |

---

## 3. L'org Salesforce

Le demo girano su una **SDO** (Simple Demo Org), un'org dimostrativa Salesforce già popolata. Nell'org usata
dal progetto (ClaudeOrg) ci sono:

| App / funzionalità | Cosa serve alla demo |
|---|---|
| **Sales/Service Cloud (CRM)** | Contiene i record della demo: oggetti custom e **Person Account** (i clienti della demo FSC) |
| **Data Cloud / Data 360** | Riceve i dati dal CRM tramite il **connettore Salesforce CRM** ("Home") e li tiene in tabelle chiamate **DLO** |
| **Tableau Next** | Workspace, **semantic model** (il modello dati con metriche e relazioni), visualizzazioni e dashboard |
| **Agentforce** | L'agente **Tableau Next Concierge** risponde a domande in linguaggio normale usando il semantic model |
| **Lightning App Builder** | Le app Lightning delle demo (es. *Acme Wealth*), con pagine record e scheda cliente |
| **Flow** | Il pulsante *Create Follow-up Task* della dashboard lancia un Flow che crea un'attività nel CRM |
| **Risorse statiche SDO** | Le foto delle clienti nella scheda (immagini già presenti nella SDO) |

### Cosa crea una demo nell'org

```mermaid
flowchart TB
    subgraph CRM["CRM"]
        OBJ["Oggetti custom &lt;slug&gt;_&lt;Oggetto&gt;__c<br/>o Person Account con etichetta TNB_Demo__c"]
        PS["Permission set TNB_&lt;workspace&gt;"]
        APP["App Lightning + pagine record<br/>+ scheda cliente (componente LWC)"]
        FLOW["Flow 'Follow-up' → Task"]
        LOGO["Logo (Content Asset)"]
    end
    subgraph DC["Data Cloud"]
        DS["Data stream dal connettore CRM"]
        DLO["DLO &lt;slug&gt;_&lt;Oggetto&gt;_c_Home__dll"]
        DS --> DLO
    end
    subgraph TN["Tableau Next · workspace &lt;slug&gt;_&lt;use_case&gt;"]
        SM["Semantic model<br/>relazioni · campi calcolati · metriche · goal<br/>business preferences per Concierge"]
        VIZ["Visualizzazioni"]
        DASH["Dashboard"]
        SM --> VIZ --> DASH
    end
    CONC["Concierge (Agentforce)"]

    OBJ --> DS
    DLO --> SM
    SM --> CONC
    DASH -- "pulsante della tabella" --> FLOW
    DASH -- "link al cliente" --> APP
    LOGO --> DASH
```

**Nomi da riconoscere nell'org** (esempio della demo FSC, prefisso `acme`):
- workspace e semantic model: `acme_wealth_advisor_fsc`;
- oggetti CRM: `acme_Financial_Account__c`, `acme_Client_Activity__c`, …;
- permission set: `TNB_acme_wealth_advisor_fsc`;
- DLO: `acme_Financial_Account_c_Home__dll`, ….

---

## 4. Come si carica una demo: le 11 fasi

```mermaid
flowchart LR
    F1["1 · Dati sintetici<br/>+ validazione"] --> F2["2 · Oggetti CRM,<br/>permessi, app, Flow"]
    F2 --> F3["3 · Caricamento<br/>record (Bulk API)"]
    F3 --> F4["4 · Data stream<br/>e DLO attivi"]
    F4 --> F5["5 · Sincronizzazione<br/>Data Cloud<br/>(5–15 min)"]
    F5 --> F6["6 · Workspace"]
    F6 --> F7["7 · Semantic model<br/>+ relazioni"]
    F7 --> F8["8 · Campi calcolati,<br/>metriche, goal"]
    F8 --> F9["9 · Visualizzazioni"]
    F9 --> F10["10 · Dashboard"]
    F10 --> F11["11 · Verifica<br/>+ guida demo"]
```

Le fasi 2–5 sono quelle della modalità **`crm`**, usata in ClaudeOrg: i dati passano dagli oggetti CRM e poi
in Data Cloud. Esiste anche una modalità con l'Ingestion API, che però richiede una Connected App e non si usa più.

- **Prima di caricare:** `--check` verifica l'org in pochi secondi, in sola lettura. Controlla amministratore,
  Data Cloud, connettore CRM, Tableau Next, agente Concierge e, per la demo scelta, Person Account, foto e
  Agent Readiness.
- **Se una fase fallisce:** la build si ferma e si riprende con `--from-phase <n>`. Lo stato è in `.build_state/`.
- **Prima di presentare:** `--reset` cancella i task di prova creati dal pulsante della dashboard, solo sui
  record della demo e dopo conferma.
- **Rimozione:** `--teardown` toglie dashboard, viz, semantic model, workspace e data stream. Gli oggetti
  CRM restano, a meno di usare `--purge-crm`.
- **Passo manuale finale:** attivare **Analytics Agent Readiness** sul semantic model, altrimenti Concierge
  non risponde.

---

## 5. Accesso e sicurezza

- **Login:** con `sf org login web`, cioè il login Salesforce nel browser. La CLI conserva il token sul PC; il
  builder lo chiede alla CLI a ogni build.
- **Nessuna credenziale nel progetto:** niente Connected App, password o file di chiavi. `next_orgs.json`
  contiene solo l'alias.
- **Permessi:** l'utente deve essere amministratore, perché la build crea oggetti, permission set e Flow. Il
  permission set della demo viene assegnato all'utente della CLI, e al connettore Data Cloud viene concesso
  di leggere gli oggetti della demo.
- **Conferma dell'org:** Claude chiede sempre conferma dell'org prima di toccarla.
- **Dati:** tutti sintetici. Nomi, email (`@example.com`) e telefoni (`555-…`) sono inventati.

---

## 6. I test

| Test | Cosa controlla | Tocca l'org? |
|---|---|---|
| `tests/run_all.py` | Tutto: libreria + validazione e build simulata di ogni pacchetto | No |
| `tests/test_validator.py` | Il validatore intercetta gli errori noti | No |
| `tests/test_acme_equivalence.py` | La libreria produce gli stessi payload dello script Acme originale | No |
| `tests/test_crm.py` | Le regole del caricamento via CRM | No |
| `tests/test_orgtools.py` | Controllo dell'org e reset dei task, su un'org finta | No |

I test di validatore, equivalenza e CRM usano il pacchetto `tests/fixtures/wealth_advisor_pack`, che non è una
demo da caricare. Il test di equivalenza lo confronta con lo script Acme originale,
`tests/fixtures/acme_original_script.py`.

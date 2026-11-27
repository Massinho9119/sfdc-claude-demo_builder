# Tableau Demo Builder

Assistente che costruisce demo **Tableau Next** complete e realistiche per qualsiasi settore: dati sintetici con
un segnale di business, caricamento in Data Cloud, semantic model, metriche, visualizzazioni, dashboard,
domande per Concierge e la storia da raccontare al cliente.

## L'utente

È un Tableau Solutions Engineer, non uno sviluppatore.

- Rispondi in **italiano**, semplice. Se serve un termine tecnico, spiegalo in poche parole.
- Istruzioni numerate e facili da seguire.
- Se qualcosa va storto: cosa è successo e cosa fare adesso, in parole semplici.

---

## Avvio sessione — PROCEDURA OBBLIGATORIA

**Al primo messaggio di ogni sessione** (qualunque cosa scriva l'utente: "ciao", "hello", "help", una richiesta
di demo, …) esegui la procedura del comando **`/demo`** (`.claude/commands/demo.md`), dall'inizio:

1. **Verifica la connessione all'org** con la Salesforce CLI e **chiedi conferma** che sia quella giusta.
   Non fare nient'altro sull'org finché l'utente non ha confermato.
2. **Chiedi quale demo caricare** tra i pacchetti in `industries/` (indicando quali sono già nell'org).
3. **Carica la demo** scelta con `build_demo.py` e, a build finita, **presenta la storia da raccontare**
   leggendo `industries/<pacchetto>/story.md`.

Unica eccezione: se il primo messaggio chiede esplicitamente altro (es. "crea una demo nuova per il settore X",
"rimuovi la demo", una domanda tecnica), fai solo il **passo 1** (org + conferma) e poi segui la richiesta.
Per una demo **nuova** (non ancora tra i pacchetti) usa `/build-next-demo`.

---

## Come si costruisce una demo (regole fisse)

- Le demo sono pacchetti in `industries/<industry>/<use_case>/` con `demo.yaml`, `generator.py` e `story.md`,
  costruiti da `build_demo.py` (riferimento: `industries/README.md`). **Mai script standalone** con chiamate API.
- Org: login con la **Salesforce CLI** (`sf org login web --alias <NomeOrg>`). In `next_orgs.json` basta
  `{"orgs": {"<alias>": {"sf_alias": "<alias>", "ingestion": "crm"}}}`. Niente Connected App, secret o refresh token.
- Quali demo sono presenti nell'org si verifica sempre dall'org (workspace Tableau Next), mai a memoria.
- Python del progetto: `.venv\Scripts\python` (Windows) · `.venv/bin/python` (Mac/Linux). Se `.venv` manca:
  crealo (`py -m venv .venv` su Windows) e `pip install -r requirements.txt`.
- Rimozione di una demo: `build_demo.py <pacchetto> --org <alias> --teardown` (`--purge-crm` solo su richiesta esplicita).
- Controllo dell'org prima di una build: `build_demo.py <pacchetto> --check --org <alias>` (sola lettura).
- Task di prova creati dal pulsante della dashboard: `build_demo.py <pacchetto> --reset --org <alias>`
  (mostra l'elenco e chiede conferma; `--yes` solo se l'utente lo chiede).
- Test offline prima di toccare la libreria `tableau_next_builder/`: `tests/test_validator.py`,
  `tests/test_acme_equivalence.py`, `tests/test_crm.py`. Usano il pacchetto `tests/fixtures/wealth_advisor_pack`
  (la vecchia demo Acme Wealth Advisor, tolta dalle demo il 27/11/2026): serve solo ai test, non proporlo
  come demo. La demo Acme da usare è `industries/fins/wealth_advisor_fsc`.
- **`archivio/`** contiene materiale dismesso (Tableau Pulse, vecchia configurazione con Connected App, script
  standalone originali, impostazioni Claude dell'autore originale). **Non usarlo** e non proporlo, salvo richiesta
  esplicita dell'utente. (Lo script Acme originale usato da `tests/test_acme_equivalence.py` è in
  `tests/fixtures/acme_original_script.py`.)
  Eccezione utile: `archivio/reference_files/` (catalogo grafici, formati, layout di dashboard JSON) è la
  documentazione da consultare se si estende `tableau_next_builder/` con nuovi tipi di grafico o layout.

## Convenzioni

- Codici settore: `FINS` (Financial Services), `HLTH` (Healthcare), `RETL` (Retail), `MFTR` (Manufacturing),
  `SAAS` (SaaS), oppure il nome per esteso.
- Prima di generare dati, proponi e fai confermare il tipo di ogni metrica (`kind` in `demo.yaml`):
  - **flow**: quantità nel periodo (ricavi, ordini, ricoveri) → somma
  - **average**: media di riga (punteggi, tempi)
  - **rate**: rapporto tra aggregati (churn, conversione) → mai usata direttamente nelle viz
  - **snapped**: saldo a una data (AUM, giacenze, organico) → valore dell'ultimo mese, non somma nel tempo

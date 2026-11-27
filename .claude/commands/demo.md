Carica una demo Tableau Next già pronta nell'org Salesforce e consegna la storia da raccontare.
Segui i passi **nell'ordine**, senza saltarne. Parla in italiano semplice: l'utente è un Solutions Engineer,
non uno sviluppatore. Python del progetto: `.venv\Scripts\python` su Windows, `.venv/bin/python` su Mac/Linux.

## Passo 0 — Ambiente (silenzioso, solo se serve)
Se `.venv` non esiste: crealo e installa `requirements.txt`. Se `sf` non risponde (`sf --version`), spiega
che serve la Salesforce CLI e fermati.

## Passo 1 — Org: verifica e conferma (OBBLIGATORIO prima di tutto il resto)
1. Esegui `sf org list --json` e tieni le org con `connectedStatus` = `Connected`. La stessa org può comparire
   in più elenchi (`nonScratchOrgs`, `other`, …): togli i doppioni per username.
   - **Nessuna org connessa** → spiega di eseguire `sf org login web --alias <NomeOrg>` e fermati.
2. Per ogni org connessa mostra **alias, username e instance URL** (mai token o auth URL).
3. Chiedi conferma con AskUserQuestion: *"Sei connesso a questa org: <alias> — <username> (<instance>).
   È quella giusta?"*. Con più org, fai scegliere quale usare. Se l'utente dice che non è quella giusta,
   spiega `sf org login web --alias <NomeOrg>` e fermati.
4. Assicurati che `next_orgs.json` contenga l'org scelta come `{"sf_alias": "<alias>", "ingestion": "crm"}`
   (aggiungi la voce se manca, non toccare le altre).

## Passo 2 — Quale demo
1. Elenca i pacchetti con `build_demo.py --list` e, per ciascuno, leggi la prima sezione di `story.md`
   ("In una frase") per descriverlo in una riga.
2. Controlla cosa c'è già nell'org: `sf api request rest "services/data/v65.0/tableau/workspaces" --target-org <alias>`
   (path **senza** slash iniziale); i nomi sono in `workspaces[].name` (ignora i `name` annidati di createdBy).
   Il workspace di un pacchetto si chiama `<slug>_<use_case>` (es. `nshn_ed_operations`).
3. Chiedi con AskUserQuestion quale demo caricare, indicando quali sono **già presenti** nell'org.
4. Se nell'org ci sono **altre** demo del builder, chiedi se rimuoverle prima (teardown) oppure lasciarle.
   Default consigliato: lasciarle. Non usare mai `--purge-crm` senza richiesta esplicita.
5. Se la demo scelta è già presente, chiedi se **ricostruirla** (teardown + build, ~15 min) oppure solo
   **ricevere la storia** (salta al Passo 4).

## Passo 3 — Caricamento
0. Controlla l'org (sola lettura, pochi secondi): `build_demo.py <pacchetto> --check --org <alias>`.
   Se ci sono ❌, spiega in parole semplici cosa manca e fermati: la build fallirebbe. Gli ⚠️ si riportano
   all'utente ma non bloccano.
1. Annuncia in una riga cosa verrà creato: workspace, semantic model, metriche, viz, dashboard e, in modalità
   `crm`, gli oggetti custom `<slug>_<Oggetto>__c` + permission set `TNB_<workspace>` nel CRM dell'org.
2. Teardown eventuali (Passo 2.4/2.5): `build_demo.py <pacchetto> --org <alias> --teardown --yes`.
3. Build: `build_demo.py <pacchetto> --org <alias>` **in background**, output su file di log. Dura 15–20 minuti
   (l'attesa più lunga è la sincronizzazione Data Cloud). Dillo all'utente e attendi la notifica, senza polling.
4. Se una fase fallisce: leggi l'errore nel log, correggi la causa, riprendi con `--from-phase <n>`.
   Non ripartire da zero. Se la causa non è chiara, spiega il problema all'utente prima di toccare la libreria.

## Passo 4 — Consegna e storia
1. Link al workspace (`<instance>/tableau/workspace/<workspace>`) e percorso della guida generata.
2. Ricorda il passo manuale: **Analytics Agent Readiness** (Data 360 → Semantic Model → AI Optimization),
   senza il quale Concierge non risponde. Per sapere se è già attivo: `build_demo.py <pacchetto> --check --org <alias>`.
   Se la demo ha il pulsante dei task, ricorda che prima di presentare si cancellano i task di prova con
   `build_demo.py <pacchetto> --reset --org <alias>` (chiede conferma; `--yes` solo se l'utente l'ha chiesto).
3. Leggi `industries/<pacchetto>/story.md` e presenta la storia in chat: "In una frase", persona, storia,
   tabella dei numeri, percorso della demo, messaggio di valore e la sezione **Attenzione** (nei pacchetti
   con la struttura nuova: **Le parole della demo**, **Prima della demo** e **Se ti chiedono…**; la sezione
   "Note per chi prepara l'org" non va presentata).
4. Numeri: i dati dipendono dalla data della build, quindi i valori di `story.md` sono indicativi. Se la build è
   appena girata, verifica 2–3 numeri chiave con una query Data Cloud
   (`sf api request rest "services/data/v62.0/ssot/queryv2" --method POST --body @file.json`; i campi DLO si
   chiamano `<campo>_c__c`, i DLO `<slug>_<Oggetto>_c_Home__dll`) e aggiorna i valori in chat se differiscono.
5. Chiudi indicando come rimuovere la demo: `build_demo.py <pacchetto> --org <alias> --teardown`.

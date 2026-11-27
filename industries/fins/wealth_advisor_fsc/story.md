# Acme Financial — Wealth Advisor (stile FSC) · La storia da raccontare

> Numeri calcolati sui dati e verificati in Data Cloud il 30/10/2026, giorno della build. I dati si spostano
> con la data della build (l'ultimo mese è sempre quello corrente) e la dashboard parte dall'inizio
> dell'anno: i valori "da inizio anno" cambiano con il mese della build. Arrotonda pure.

## In una frase
**Allerta precoce sulla perdita dei clienti di valore, vista dentro il portafoglio**: gli High Net Worth
spostano i titoli in liquidità, chiudono il conto titoli e poi se ne vanno, mentre il patrimonio totale
sembra tenere.

## Il cliente e la persona
Acme Financial è una società di wealth management con 12 consulenti e 150 clienti in tre segmenti:
Mass Affluent (< 1 M$), High Net Worth (1–5 M$), Ultra High Net Worth (> 5 M$).
I dati seguono il modello di **Financial Services Cloud**: clienti, conti (Financial Account), posizioni
(Financial Holding) e obiettivi finanziari (Financial Goal).
Protagonista: **Sarah Mitchell**, **Head of Wealth Advisory** (il "Welcome" della dashboard): guida i 12
consulenti e risponde del patrimonio di tutti i 150 clienti. Deve capire *quali* clienti l'azienda sta
perdendo, *di quale consulente sono* e intervenire con lui *prima* che chiudano l'ultimo conto.
Per questo la dashboard mostra tutti i consulenti e ha il filtro Advisor. Se qualcuno chiede: Sarah non
è il consulente dei clienti (Hannah Reyes, per esempio, è seguita da **Marcus Delgado**).

## La storia
> "Negli ultimi sei mesi gli High Net Worth hanno iniziato ad andarsene, un conto alla volta. Prima
> vendono i titoli e tengono liquidità, poi chiudono il conto titoli e la gestione patrimoniale, infine
> chiudono la relazione. Il patrimonio totale tiene, perché gli Ultra High Net Worth compensano,
> quindi nei report nessuno se n'è accorto."

| Segnale | Prima | Oggi |
|---|---|---|
| AUM totale | ~581 M$ un anno fa | **~559 M$ (−4%)**: sembra stabile |
| AUM segmento High Net Worth | ~155 M$ sei mesi fa | **~136 M$ (−13%)** |
| Net New Assets al mese | ~9 M$ | **~4,7 M$** negli ultimi 3 mesi; da inizio anno 73,5 M$ = **77% del goal di 96 M$** |
| Churn High Net Worth | ~2% al mese | **4,4% da inizio anno, 18,5% nell'ultimo mese** |
| Churn medio da inizio anno | goal ≤ 2% | **2,8%** |
| Wallet share media | goal 42% | **39,3% da inizio anno, 37,1% nell'ultimo mese** |
| Conti chiusi dagli High Net Worth | 3 nei sei mesi precedenti | **26 negli ultimi sei mesi** (tutti gli altri clienti insieme: 7) |
| Quali conti chiudono gli HNW (ultimi 6 mesi) | — | Brokerage 11 · Managed Portfolio 7 · Cash Management 5 · Trust 3 · Retirement 0 |
| Liquidità nei portafogli | ~30% negli altri segmenti | **~40% negli High Net Worth** |
| Obiettivi "Off Track" | 6% Mass Affluent · 17% Ultra HNW | **43% degli High Net Worth** |

## La dashboard
Header con logo, titolo e "Welcome, Sarah Mitchell" · filtri (periodo, Client Tier, Advisor, Client) ·
5 metriche con trendline (AUM, Net New Assets, Churn, Wallet Share, **Accounts Closed**) · 3 grafici
interattivi (AUM Trend, Churn by Segment, AUM by Region) · tabella operativa
dei clienti con link al CRM e pulsante **Create Follow-up Task**.

## Percorso (circa 10 minuti)
1. **Le metriche in alto.** *"A colpo d'occhio il patrimonio tiene… ma guardate i goal e i conti chiusi."*
   Net New Assets sotto l'obiettivo con 2 mesi da fare, churn e wallet share fuori target, conti chiusi in
   aumento. A schermo il 05/11/2026: AUM 559 M$ (−3,7%), Net New Assets 82,4 M$ (85,7% del goal di 96 M$),
   churn 2,61%, wallet share 39,4%, Accounts Closed 47 (+17,5% sull'anno prima).
2. **AUM Trend:** *"La curva oscilla ma non crolla: per questo nessuno ha dato l'allarme."*
3. **Churn Rate by Segment:** **clicca la barra High Net Worth**: tutta la dashboard si filtra.
   *"Il problema è concentrato nel segmento più redditizio."* Accounts Closed mostra 28 conti chiusi da
   inizio anno solo in questo segmento.
4. **Accounts Closed (con il filtro High Net Worth ancora attivo):** *"E non se ne vanno di colpo: chiudono
   un conto alla volta. Prima i titoli e le gestioni, la previdenza per ultima."* Lo mostri bene sul record
   di Hannah al passo 5 (Trust e Cash Management chiusi, resta la previdenza).
5. **Client Action List:** *"Ecco chi chiamare domani."* Filtra Client Tier o clicca la barra High Net
   Worth, seleziona **una sola riga** (es. **Hannah Reyes**, Philadelphia) e premi **Create Follow-up Task**.
   Si apre una finestra con tre campi; compilala davanti al cliente, raccontando cosa stai facendo:
   - **Subject**: già pronto ("Follow-up: Hannah Reyes"). Cambialo in *"Retention call – portfolio review"*.
   - **Due Date**: parte da oggi. Metti **domani**: *"la chiamo domani mattina"*.
   - **Comments**: *"Joint call with her advisor Marcus Delgado. Closed Trust and Cash Management in May.
     Churn risk 94%, wallet share 35%. Review retirement plan and cash allocation before she moves the
     last account."* (*"Coinvolgo subito il suo consulente."*)
   - Premi il pulsante in basso a destra: compare "Task created for Hannah Reyes"; poi **Finish**.
   *"Sarah non ha dovuto aprire un'altra applicazione, né ricopiare niente: l'attività è già nel CRM,
   con priorità alta, assegnata a lei."* (Priorità High e stato Not Started li imposta il pulsante.)
   Poi clicca il suo **nome** → *Open client in CRM*: si apre in una nuova scheda il suo **Person Account**
   nell'app **Acme Wealth**. A sinistra la scheda cliente con la **foto**: contatti, età (36), tier, AUM
   2,1 M$, net worth 6 M$ e le barre **Wallet Share 35% · Churn Risk 94% · Engagement 19%**. Al centro i
   conti: Trust e Cash Management **chiusi a maggio**, resta la previdenza. A destra, nel pannello
   **Activity → Upcoming & Overdue**, il task appena creato con la scadenza di domani.
   *"Dall'insight all'azione, e l'azione è già nel CRM, sul record del cliente."*
6. **Concierge:** *"Ora vediamo cosa succede quando Sarah fa semplicemente una domanda."*
   Apri il pannello con il pulsante **Agentforce** in alto a destra della dashboard e, dal menu a tendina
   accanto al nome, scegli **Tableau Next Concierge** (non "Data 360 Data Q&A Agent", che ignora il semantic
   model e dà numeri sbagliati). Fallo prima della demo: ogni risposta richiede circa un minuto.
   Risposte verificate il 05/11/2026 (circa un minuto ciascuna):
   - "How many accounts were closed by High Net Worth clients this quarter?" → usa la metrica Accounts
     Closed: **12** a novembre (gli ultimi due mesi di dati). Il numero cambia col mese, vedi Attenzione.
   - "Show me total market value by asset class." → **Cash 185,5 M$** prima voce, poi Equities 169,4 M$,
     Fixed Income 113,4 M$, Funds & ETFs 60,0 M$, Alternatives 30,7 M$, con grafico.
     *"Un terzo del portafoglio è fermo in liquidità: è il segnale che qualcuno si prepara a uscire."*
   - "Which clients have financial goals off track?" → **48 obiettivi su 41 clienti, il 73% degli High
     Net Worth** (35), con analisi per tipo di obiettivo: la lista per la prossima revisione del piano.
   - "What percentage of total market value is held in cash for each client segment?" → **High Net Worth
     40,4%** contro Ultra HNW 31,0% e Mass Affluent 30,2%, con grafico e conclusione ("nearly 10 percentage
     points higher"). *"Ecco la liquidità parcheggiata: è il segmento che si prepara a uscire."*

   **Il momento wow — quanti soldi sono a rischio:**
   - "Which High Net Worth clients have a churn risk score of 70 or higher? Show their current AUM and
     advisor, and tell me the total assets at risk." → **16 clienti, 39,2 M$ di patrimonio a rischio**, con
     grafico a barre per cliente, la classifica (Hannah Ibarra 97, **Hannah Reyes 94 con Marcus Delgado**,
     Patrick Holloway e Lucia Patel i più grandi da 3,7–3,9 M$) e l'esposizione per consulente (Vanessa
     Fischer 3 clienti, Marcus Delgado 3). *"In un minuto Sarah sa quanto vale il problema, chi chiamare
     e con quale consulente. Prima ci voleva un analista e una settimana."*
   - **Il perché, dai dati del CRM:** "Why are the High Net Worth clients with a churn risk score of 70 or
     higher at risk? Compare them with the other High Net Worth clients on engagement score, wallet share,
     closed financial accounts and off-track goals, and explain the main drivers." → grafico di confronto e
     una diagnosi ordinata:
     - **#1 crollo dell'engagement** (critico): i clienti a rischio hanno in media **32**, meno della metà
       degli altri → *"non vengono raggiunti, non rispondono, o se ne sono già andati con la testa"*;
     - **#2 conti chiusi**: **20 nel 2026** solo per questi 16 clienti → *"stanno smontando la relazione,
       non sono solo silenziosi"*;
     - **cosa NON spiega il rischio**: la wallet share è uguale nei due gruppi, quindi *"il rischio è
       difficile da vedere guardando solo l'AUM"*; gli obiettivi off track da soli sono fuorvianti.
     *"Non è solo un punteggio: Concierge mi spiega perché, con i dati del CRM, e mi dice anche dove non
     guardare."*
     ⚠️ I numeri del gruppo di confronto sono approssimati (dice engagement 71 e 15 conti chiusi; nei dati
     sono ~63 e 8): cita quelli dei clienti a rischio, che sono esatti, e le conclusioni, che sono giuste.

   **Focus sull'account di Hannah** (scrivi sempre "the client Hannah Reyes": senza "client" Concierge la
   cerca tra i consulenti e non la trova):
   - "Show me the monthly wallet share and net new assets for the client Hannah Reyes over the last 12
     months." → grafico mensile: wallet share ferma al **45%** poi in calo fino a **~35–37%**, raccolta netta
     **negativa** negli ultimi mesi; conclude che Hannah *"may be moving assets to a competing institution"*
     e suggerisce un check-in del consulente.
   - "List the financial accounts of the client Hannah Reyes with account type, status, balance and close
     date. What does it tell us?" → tabella dei 3 conti (Retirement aperto 2,1 M$; Trust e Cash Management
     chiusi a maggio) e la lettura: *"The May 2026 closures were the inflection point… the Retirement account
     may be the final holdout before full attrition."* (Dice che la wallet share è "probabilmente sotto il
     30%": in realtà è 35%. Se qualcuno lo nota, è una sua stima.)
   - *Da evitare:* chiedere l'asset allocation di Hannah confrontata con gli altri HNW: risulta che ha
     **meno** liquidità della media (ha già chiuso il conto liquidità) e la risposta contraddice la storia.

   - **Bonus:** "Which advisors are underperforming in retention?" → Concierge sceglie da solo il churn
     da inizio anno e mostra la classifica: **Marcus Delgado** (Southwest, 4,3%, 10 conti chiusi) e
     **Julia Harper** (Northeast, 4,0%) in testa, con la nota sul metodo usato.
     *"Non ho dovuto spiegare cosa vuol dire 'underperforming': ha usato la definizione di churn del modello.
     E Marcus Delgado, il consulente di Hannah, è il primo della lista: so con chi parlare per primo."*

## Il messaggio di valore
- **Da reattivo a proattivo:** chiusure parziali e liquidità in aumento si vedono mesi prima della
  chiusura del rapporto.
- **Il dato dove lavora il consulente:** gli stessi oggetti di Financial Services Cloud (clienti, conti,
  posizioni, obiettivi) alimentano dashboard, metriche e Concierge.
- **Dall'insight all'azione in un clic:** dal grafico al cliente, dal cliente al task nel CRM.
- **Self-service per chi non è analista:** domande in linguaggio naturale, nessun report da aspettare.
- **Il ritorno:** ~20 M$ di AUM High Net Worth persi in sei mesi e 26 conti chiusi. Trattenerne anche
  una parte ripaga la piattaforma.

## Attenzione
- **I clienti sono Person Account veri** dell'org (scheda "Accounts" dell'app Acme Wealth), etichettati
  `TNB_Demo__c = acme_wealth_advisor_fsc`. Nella scheda Accounts compaiono anche gli Account dell'SDO
  (Tech Labs, Omega Inc., …): in demo apri i clienti dalla dashboard, non dall'elenco. Dashboard e
  Concierge vedono **solo** i 150 clienti della demo.
- **Conti, posizioni e obiettivi imitano FSC** ma sono oggetti custom. Non aprire Setup e non promettere i
  componenti FSC standard (Household, mappa delle relazioni).
- I consulenti hanno nomi realistici (es. Julia Harper), ma non sono utenti Salesforce.
- **Il churn HNW è irregolare mese per mese** (0% ad aprile, 1,9% a luglio e agosto, 18,5% a ottobre).
  Parla del dato da inizio anno (4,4% contro ~2% prima) o dell'ultimo mese, non di "4–5% ogni mese".
- **L'AUM totale cala solo del 4%** in un anno (non del 15% come nella demo Acme originale): usalo come
  "il totale tiene", non come "il totale crolla".
- **I dati di conti, posizioni e obiettivi sono valori attuali**, senza data: il filtro periodo della
  dashboard non li sposta. Per questo il grafico "Balance by Account Type" è stato tolto (05/11/2026):
  non raccontava il calo. Se qualcuno chiede i saldi per tipo di conto, chiedili a Concierge.
- **Anche gli Ultra High Net Worth hanno churn** (2,9% da inizio anno: pochi clienti, molto rumore).
  Di' "**il patrimonio** degli altri segmenti è stabile", non "gli altri segmenti sono stabili".
- **Brokerage: metà dei conti risulta chiusa** sull'intero storico (53 su 110). Se qualcuno filtra lo
  stato dei conti senza segmento, il numero sembra alto: riportalo agli ultimi sei mesi degli HNW.
- **La liquidità è alta per tutti** (~30%) perché i conti Cash Management sono quasi solo liquidità.
  Il messaggio è il confronto: 40% negli HNW contro 30% negli altri.
- **Concierge in un'org nuova:** serve un agente attivo creato dal modello *Analytics and Visualization V2*
  (Agentforce Studio), con un permission set che ne dia l'accesso all'utente, e il toggle **Turn On AI
  Features** attivo in Tableau Next → Administration → Admin Home (senza, risponde sempre "unexpected error").
  Su ClaudeOrg è già tutto configurato (Tableau Next Concierge).
- **Le date della dashboard e di Concierge scorrono col calendario.** Il semantic model sposta i dati in modo
  che l'ultimo mese generato coincida con il mese corrente: se fai la demo un mese dopo la build, i dati di
  ottobre appaiono come novembre. Per questo "this quarter" o "da inizio anno" cambiano col mese (es. a
  novembre Accounts Closed da inizio anno vale 47, non 45). I saldi di conti, posizioni e obiettivi non
  hanno data e restano fissi.
- **Ogni prova crea un task vero su Hannah.** Prima della demo apri la sua scheda e cancella i task delle
  prove (pannello Activity → freccia del task → Delete), così il pannello è vuoto e si vede comparire quello nuovo.
- I goal valgono sull'anno solare: se cambi il periodo della dashboard spariscono dai riquadri.
- Nomi, email (@example.com) e telefoni (555-…) sono inventati: dillo se qualcuno chiede da dove arrivano.

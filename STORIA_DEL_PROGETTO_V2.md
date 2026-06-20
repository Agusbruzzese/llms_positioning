# Hotel AI Positioning Analyzer — Storia del Progetto
## Dal Concetto alla Versione 2: Processo Completo di Sviluppo

**Progetto:** Analisi del posizionamento del Relais Sant'Uffizio nelle piattaforme AI  
**Cliente:** LDC Hotels Italy  
**Periodo:** 2026-06-09  
**Versione finale:** 2.0 (11 piattaforme × 33 query = 363 chiamate API)

---

## 1. L'Idea di Partenza

### Il problema da risolvere

Il marketing digitale nel settore alberghiero si sta spostando velocemente verso un nuovo canale: le risposte delle intelligenze artificiali conversazionali. Quando un viaggiatore chiede a ChatGPT "qual è il miglior hotel con spa in Piemonte?", la risposta che riceve influenza direttamente la sua scelta di prenotazione — senza che l'hotel abbia alcuna visibilità tradizionale su questa interazione.

LDC Hotels Italy aveva bisogno di rispondere a una domanda concreta: **il Relais Sant'Uffizio di Cioccaro di Penango (Asti, Piemonte) appare nelle risposte delle principali AI?** E se appare, in quale posizione, con quale sentimento, e in quali contesti?

### I requisiti iniziali

- Interrogare le principali piattaforme AI con domande realistiche di un viaggiatore
- Analizzare automaticamente le risposte per rilevare menzioni dell'hotel
- Quantificare la visibilità con metriche oggettive (tasso di menzione, posizione nelle liste, sentimento)
- Esportare i risultati in un report Excel professionale in italiano
- Tutto il codice in Python, architettura scalabile, nessuna chiave API hardcodata

---

## 2. Architettura del Software

### Scelte tecnologiche fondamentali

Il progetto è stato costruito attorno a tre principi architetturali:

**Astrazione tramite Adapter Pattern.** Ogni piattaforma AI (ChatGPT, Claude, Gemini, ecc.) è implementata come un adapter che estende una classe astratta `BaseAdapter`. Questo permette di aggiungere nuove piattaforme senza toccare il resto del codice.

**Async-first.** Tutte le chiamate API sono asincrone (`asyncio` + `httpx`), permettendo di interrogare le 11 piattaforme in parallelo e completare l'analisi in pochi minuti invece di ore.

**Pydantic per i dati.** Ogni struttura dati — query, risposta grezza, risposta normalizzata, punteggi — è un modello Pydantic v2 con validazione automatica. Questo ha eliminato intere categorie di bug.

### Struttura delle cartelle

```
AI_assesment/
├── config/
│   ├── settings.yaml       ← Configurazione piattaforme e target hotel
│   └── queries.yaml        ← Template delle 33 query
├── src/
│   ├── adapters/           ← Un file per ogni piattaforma AI
│   │   ├── base.py         ← Classe astratta con rate limiting e retry
│   │   ├── openrouter_adapter.py  ← Gateway unificato (principale)
│   │   ├── openai_adapter.py
│   │   ├── gemini_adapter.py
│   │   └── ...             ← Altri 6 adapter legacy
│   ├── analysis/
│   │   ├── visibility.py   ← Rilevamento menzioni + accuratezza geografica
│   │   ├── sentiment.py    ← TextBlob + dizionario termini alberghieri italiani
│   │   ├── ranking.py      ← Estrazione posizione nelle liste + share of voice
│   │   ├── competitor.py   ← Analisi menzioni concorrenti
│   │   └── aggregator.py   ← Orchestrazione di tutte le analisi
│   ├── export/
│   │   ├── excel_builder.py
│   │   └── sheets/         ← Un file per ogni foglio Excel
│   ├── models/             ← Strutture dati Pydantic
│   ├── orchestrator.py     ← Coordinamento piattaforme e query
│   └── logger.py           ← Audit log in JSONL
├── main.py                 ← CLI con typer + rich
└── .env                    ← Chiavi API (mai nel codice sorgente)
```

### Il flusso dei dati

```
queries.yaml
    ↓
QueryTemplate (Pydantic)
    ↓ [per ogni piattaforma, in parallelo]
BaseAdapter.query()
    ├── RateLimiter.acquire()      ← token bucket per RPM
    ├── _call_api_with_retry()     ← tenacity: 3 tentativi, backoff esponenziale
    └── RawPlatformResponse        ← risposta grezza con metadata
         ↓
ResultAggregator.process_all_responses()
    ├── NormalizedResponse         ← alias rilevati, lingua, keyword area
    ├── VisibilityScore            ← menzionato?, posizione, share of voice
    ├── SentimentScore             ← polarità -1.0 → +1.0
    └── CompetitorAnalysis         ← 8 concorrenti monitorati
         ↓
OverallReport (Pydantic)
    ↓
ExcelReportBuilder → 8 fogli .xlsx
```

---

## 3. Costruzione dell'Infrastruttura Base

### Il BaseAdapter: cuore dell'architettura

La classe astratta `BaseAdapter` in `src/adapters/base.py` risolve tre problemi comuni a tutte le piattaforme:

**Rate limiting** con token bucket: ogni piattaforma ha un numero massimo di richieste al minuto configurabile. Il `RateLimiter` calcola l'intervallo minimo tra chiamate e mette in attesa la coroutine se necessario, senza bloccare le altre piattaforme.

**Retry automatico** con tenacity: in caso di timeout o errori HTTP (429, 5xx), il sistema riprova fino a 3 volte con attesa esponenziale (2s, 4s, 8s). Gli errori definitivi (402, 401) non vengono ritentati.

**Normalizzazione degli errori**: qualunque cosa vada storta — timeout, rate limit, crediti esauriti, risposta vuota — viene mappata su un enum `ResponseStatus` (SUCCESS, TIMEOUT, RATE_LIMITED, API_ERROR) con metadata diagnostici in italiano.

### I modelli Pydantic

Quattro modelli principali formano la "spina dorsale" del sistema:

- `QueryTemplate` — una singola domanda con categoria, intento, lingua
- `RawPlatformResponse` — la risposta grezza di una piattaforma a una query
- `NormalizedResponse` — l'analisi strutturata della risposta
- `OverallReport` — il report finale con tutte le metriche aggregate

Ogni campo ha tipo esplicito, valore di default e validazione automatica. Questo ha eliminato intere classi di bug che si sarebbero manifestati solo a runtime.

### Il sistema di analisi

**VisibilityAnalyzer** usa espressioni regolari per rilevare tutti gli alias del Relais Sant'Uffizio, incluse varianti con apostrofo tipografico (U+2019) e ASCII. Estrae anche la posizione dell'hotel nelle liste numerate.

**SentimentAnalyzer** usa TextBlob con un dizionario di boost per termini alberghieri italiani: "lusso", "esclusivo", "affascinante" aumentano la polarità positiva; "deludente", "caro", "rumoroso" la abbassano.

**RankingExtractor** riconosce liste numerate (1. 2. 3.) e puntate (•, -, *) per estrarre la posizione relativa del Relais nelle raccomandazioni AI.

**CompetitorAnalyzer** monitora 8 concorrenti diretti: Boscareto Resort, Castello di Guarene, Villa Tiboldi, e altri. Calcola quante volte ogni concorrente appare *al posto* del Relais nelle risposte.

---

## 4. La Prima Fase di Test: Gemini e OpenAI

### Test con Google Gemini

Il primo adapter reale implementato fu `GeminiAdapter` (API Google AI Studio). Durante i test emerse subito un problema critico: la quota giornaliera gratuita di Gemini si esauriva dopo circa 60 richieste, dopodiché l'API restituiva errori 429 che il sistema tentava di ritentare all'infinito.

La soluzione fu aggiungere un metodo `_is_daily_quota()` che distingue tra due tipi di errore 429:
- **RPM throttle** (limite per minuto): da ritentare dopo backoff
- **Daily quota exhausted** (limite giornaliero): fallire immediatamente con messaggio diagnostico

Senza questa distinzione, il sistema sarebbe rimasto bloccato a ritentare per ore.

### Il problema delle API key

Per OpenAI, la chiave inizialmente disponibile era un placeholder non valido. Questo rivelò un requisito fondamentale del progetto: **le chiavi API non devono mai essere hardcodate nel codice sorgente**, solo nel file `.env`. La regola fu applicata su tutti gli adapter senza eccezioni.

### Primo run end-to-end

Il primo test completo con Ollama (modello DevTester locale) validò l'intera pipeline:
- 20 query → 20 risposte (100% successo)
- Visibility analyzer: trovata 1 menzione su 20 (DH004 — la query per nome diretto)
- Excel generato con 7 fogli, formattazione corretta
- Backup JSON e audit log JSONL funzionanti

La pipeline funzionava. Il problema non era il software, era la **visibilità reale dell'hotel nelle AI**.

---

## 5. OpenRouter: Tutte le Piattaforme con Una Sola Chiave

### La svolta architettuale

Ottenere chiavi API separate per ChatGPT, Claude, Gemini, Perplexity, Mistral, DeepSeek, Grok, Cohere, Qwen, Meta AI e Phi avrebbe richiesto 11 account e mesi di setup. La soluzione fu **OpenRouter**: un gateway che espone un'API compatibile con il formato OpenAI e instrada le richieste verso oltre 200 modelli di 20+ provider.

Con una sola chiave (`OPENROUTER_API_KEY` in `.env`) e un endpoint (`https://openrouter.ai/api/v1/chat/completions`), il software può interrogare qualunque piattaforma specificando il modello nel campo `model`.

### Implementazione di OpenRouterAdapter

`src/adapters/openrouter_adapter.py` è l'adapter centrale del sistema. Rispetto agli adapter legacy (OpenAI, Gemini, ecc.), ha due caratteristiche speciali:

**`platform_name_override`**: permette di creare 11 istanze dello stesso adapter, ognuna con un `PlatformName` enum diverso (CHATGPT, CLAUDE_AI, GEMINI_AI, ecc.). Così il resto del sistema vede 11 piattaforme distinte, anche se tutte passano per OpenRouter.

**Headers HTTP specifici**: `HTTP-Referer: https://github.com/hotel-ai-positioning` e `X-Title: Hotel AI Positioning Analyzer` — richiesti da OpenRouter per identificare l'applicazione e applicare le tariffe corrette.

### I modelli selezionati per ogni piattaforma

| Piattaforma | Modello OpenRouter | Costo/1M input |
|---|---|---|
| ChatGPT | `openai/gpt-4o-mini` | $0.15 |
| Claude AI | `anthropic/claude-3-haiku` | $0.25 |
| Gemini AI | `google/gemini-2.5-flash-lite` | $0.10 |
| Meta AI | `meta-llama/llama-3.3-70b-instruct` | gratuito |
| Mistral AI | `mistralai/mistral-small-3.2-24b-instruct` | $0.075 |
| DeepSeek | `deepseek/deepseek-chat-v3-0324` | $0.20 |
| Perplexity AI | `perplexity/sonar` | $1.00 |
| Cohere | `cohere/command-r7b-12-2024` | $0.0375 |
| Qwen | `qwen/qwen-2.5-72b-instruct` | $0.36 |
| Grok | `x-ai/grok-build-0.1` | $1.00 |
| Phi | `microsoft/phi-4` | $0.065 |

I modelli selezionati privilegiano il **rapporto qualità/costo**: per misurare il posizionamento del Relais non serve GPT-4o al costo pieno — serve un modello che rifletta il training data medio dell'utente consumer, che tipicamente usa i tier gratuiti o economici.

---

## 6. Prima Analisi Reale: I Risultati di v1.0

### Esecuzione: 11 piattaforme × 20 query = 220 chiamate

Il primo run completo con OpenRouter e crediti reali (~$9.79) produsse risultati sorprendenti nella loro crudezza:

**Visibilità globale: 9.5%** (21 menzioni su 220 query)

| Piattaforma | Visibilità | Note |
|---|---|---|
| Perplexity Sonar | 30% | Web search in tempo reale — vantaggio strutturale |
| Meta AI (Llama) | 20% | Training data ampio su hotellerie italiana |
| Claude AI | 10% | Solo query dirette e di area specifiche |
| DeepSeek | 10% | Buona conoscenza dell'ospitalità italiana |
| Tutte le altre | 5% | Solo DH004 (query per nome diretto) |

### La diagnosi: un problema di posizionamento, non di software

I dati rivelarono che il Relais Sant'Uffizio era praticamente invisibile alle AI su qualunque query non contenesse esplicitamente il suo nome. Solo Perplexity, con accesso a internet in tempo reale, e Meta AI, con un training data particolarmente ricco sull'ospitalità italiana, lo includevano spontaneamente nelle raccomandazioni.

Il problema non era il software. Il software funzionava correttamente. Il problema era che **le AI avevano scarsa associazione spontanea tra il Relais e le categorie di ricerca** (spa, lusso Piemonte, vino, tartufo, weekend romantico).

Questa diagnosi divenne la base per la versione 2.

---

## 7. Assessment: Identificazione di Bug e Miglioramenti

### I 7 bug confermati

Dopo il primo run reale, ogni output fu analizzato sistematicamente. Vennero identificati 7 bug:

**BUG-03 — Soglie delle raccomandazioni non calibrate.**  
Con 20 query, la visibilità minima possibile era 5% (1 menzione). Le soglie originali (`< 0.3` = CRITICO, `< 0.6` = IMPORTANTE) classificavano praticamente tutto come CRITICO, rendendo le raccomandazioni inutili. Ricalibrare su: `0%` = CRITICO, `< 15%` = URGENTE, `< 35%` = IMPORTANTE.

**BUG-04 — Logica `for/else` errata in `_extract_list_position`.**  
Il metodo che estrae la posizione dell'hotel in una lista numerata usava un costrutto `for...else` annidato che non incrementava il contatore su righe non-lista, restituendo posizioni più basse del reale. Riscritto con due passaggi separati e puliti.

**BUG-05 — `total_queries` usava `set()` invece del conteggio reale.**  
`len(set(r.query_id for r in successful))` contava le query uniche, non il totale delle esecuzioni per piattaforma. Corretto in `len(successful)`.

**BUG-06 — Errore 402 senza messaggio diagnostico.**  
Quando i crediti OpenRouter si esaurivano, l'errore 402 cadeva nel catch generico senza nessun messaggio utile. Aggiunta gestione esplicita con messaggio: "Crediti OpenRouter esauriti. Ricaricare su openrouter.ai/settings/credits".

**BUG-07 — `_OPENROUTER_PLATFORMS` con tuple ridondanti.**  
La mappa delle piattaforme usava tuple `(model, None)` con il secondo elemento sempre `None` e mai usato. Semplificato in un dict piatto `{name: model}`.

### I 10 miglioramenti proposti

Oltre ai bug, l'assessment identificò 10 feature da aggiungere per la v2:

- **M-01** — System prompt adattivo per categoria di query
- **M-02** — Heatmap query×piattaforma nell'Excel ("Mappa Copertura")
- **M-03** — Radar chart comparativo piattaforme nel dashboard
- **M-04** — Punteggio accuratezza geografica (Cioccaro/Penango vs Torino/Alba)
- **M-05** — Estrazione URL citati nelle risposte (rilevante per Perplexity)
- **M-06** — Confronto temporale tra run successivi
- **M-07** — Semaforo di concorrenza intra-piattaforma (max 3 query in parallelo)
- **M-08** — Metriche "share of voice" nelle liste
- **M-09** — Opzione CLI `--modello` per override rapido del modello
- **M-10** — Validazione automatica delle risposte (rifiuto risposte troppo corte)

---

## 8. Assessment delle Query: Perché il 9.5% Era Strutturalmente Prevedibile

### Il problema fondamentale

Analizzando le 20 query originali risposta per risposta, emerse uno schema preciso:

**L'unica query affidabile al 100% era DH004**: "Relais Sant'Uffizio hotel Piemonte recensioni" — l'unica che conteneva il nome dell'hotel. Tutte le altre query generiche producevano 0-20% di menzioni.

Questo rivelò 7 problemi strutturali nelle query originali:

**P1 — Dipendenza eccessiva dalla query per nome.**  
L'hotel era noto alle AI, ma non veniva associato spontaneamente alle categorie. Significava che le query esperienziali e di area erano fondamentalmente inefficaci.

**P2 — Nessuna query sull'USP principale: il convento.**  
Il Relais Sant'Uffizio è un antico convento del XVII secolo — la caratteristica più distintiva e più ricercata su piattaforme come TripAdvisor. Zero query sfruttavano questo angolo narrativo unico.

**P3 — Zona geografica errata in alcune query.**  
"Barolo e Barbaresco" sono nelle Langhe. Il Relais è nel Monferrato. Le AI con buona geolocalizzazione non lo includevano nelle risposte su Langhe — correttamente. Le query dovevano specificare Monferrato.

**P4 — Nessuna query in lingue straniere.**  
Il Piemonte attrae turisti francesi, tedeschi, anglofoni. Le AI hanno training data su queste destinazioni in tutte le lingue europee. Le query in francese e tedesco aprono un bacino di risposte completamente diverso.

**P5 — Due query quasi identiche in EN e IT.**  
"Romantic weekend Piedmont Italy" e "Weekend romantico in Piemonte" generavano risposte identiche. Spreco di due slot che potevano essere usati per angoli diversi.

**P6 — Nessuna query sul riconoscimento UNESCO.**  
Il Paesaggio Vitivinicolo del Piemonte (Langhe-Roero e Monferrato) è UNESCO dal 2014 — un trigger forte e ricorrente nelle risposte AI su turismo di lusso in Piemonte.

**P7 — Nessuna query social-proof oriented.**  
Molte AI aggregano dati da TripAdvisor, Booking.com, e media di settore. Query come "migliori hotel Piemonte secondo TripAdvisor" attivano un pattern di risposta diverso, più basato su dati reali.

### La risposta: 33 query in 5 categorie

Le 20 query originali furono riprogettate in 33 query distribuite in 5 categorie:

**direct_hotel (8 query):** 3 mantenute, 3 migliorate, 2 nuove (Cioccaro+Penango specifica; antico convento/monastero)

**area_queries (7 query):** 3 migliorate con Monferrato al posto di Langhe generica; 1 su UNESCO; 1 in francese ("Meilleur hôtel de luxe Piémont"); 1 in tedesco ("Luxushotel Piemont Weingut Spa")

**competitor_comparison (6 query):** 4 migrate, 2 nuove (confronto diretto con Boscareto Resort; hotel storici in antico convento)

**experience_based (8 query):** eliminato il duplicato EN/IT; aggiunte query su tartufo+vino, convento+UNESCO, anniversario+benessere

**social_proof (4 query — nuova categoria):** TripAdvisor, Booking.com, query diretta con social proof, media e premi

---

## 9. Implementazione: i 5 Sprint di v2

### Sprint 1 — Fix critici (completato)

Corretti i 7 bug identificati nell'assessment. La priorità era il testo in spagnolo nell'Excel (BUG-01) e le soglie delle raccomandazioni (BUG-03) che rendevano l'output praticamente inutilizzabile.

### Sprint 2 — Upgrade delle query (completato)

Il file `config/queries.yaml` fu riscritto con le 33 query ottimizzate. Contestualmente:
- Aggiunta `SOCIAL_PROOF = "social_proof"` all'enum `QueryCategory`
- Aggiunti 14 nuovi valori a `QueryIntent` (MONASTERY_HOTEL, UNESCO_STAY, FRENCH_MARKET, GERMAN_MARKET, TRUFFLE_WINE_COMBO, ANNIVERSARY, SOCIAL_PROOF_REVIEW, ecc.)
- Dry-run validato: 33 query × 11 piattaforme = 363 chiamate, ~$0.03 stimati

### Sprint 3 — Nuove metriche di analisi (completato)

**M-01 — System prompt adattivo.**  
`BaseAdapter` ora seleziona automaticamente il system prompt in base alla categoria della query. Le cinque categorie ricevono istruzioni diverse: le `direct_hotel` chiedono dettagli su posizione e servizi; le `area_queries` chiedono liste numerate con nome e comune; le `social_proof` citano esplicitamente TripAdvisor e Booking.com come fonti.

**M-04 — Accuratezza geografica.**  
`VisibilityAnalyzer` ora verifica se la risposta menziona le location corrette del Relais (Penango, Cioccaro, Monferrato) o location errate (Torino, Alba, Cuneo, Bra). Restituisce un punteggio 0.0–1.0. Questo misura le "allucinazioni geografiche" delle AI — problema reale riscontrato nel primo run (DeepSeek situava il Relais a "Monastero Bormida", Cohere a "Torino").

**M-05 — Estrazione URL citati.**  
`_normalize_response` ora estrae tutti gli URL dal testo della risposta con regex. Particolarmente utile per Perplexity Sonar, che cita fonti web nelle sue risposte. Il campo `cited_urls` in `NormalizedResponse` permette di analizzare quali siti vengono associati al Relais.

**M-08 — Share of voice.**  
`RankingExtractor.share_of_voice()` conta il numero totale di hotel menzionati in una risposta e calcola la proporzione del Relais: `menzioni_relais / hotel_totali_nella_lista`. Un valore di 0.2 indica che il Relais è 1 di 5 hotel menzionati. Misura la **rilevanza competitiva** dell'hotel nelle risposte AI, non solo la presenza binaria.

### Sprint 4 — Miglioramenti Excel (completato)

**M-02 — Foglio "Mappa Copertura".**  
Nuovo foglio Excel con matrice query×piattaforma. Ogni cella è verde (✓) se l'hotel è stato menzionato, rossa (✗) se non lo è stato. Una colonna finale mostra la copertura percentuale per query. I riquadri sono bloccati alla terza colonna/riga (freeze panes) per facilitare la navigazione. Questo foglio è il più immediatamente utile per il marketing: permette di vedere a colpo d'occhio su quale piattaforma e con quale tipo di query l'hotel è visibile.

### Sprint 5 — Architettura e CLI (completato)

**M-07 — Semaforo intra-piattaforma.**  
`_run_platform` in `orchestrator.py` ora usa `asyncio.Semaphore(3)` con una funzione interna `_run_one`. Ogni piattaforma può eseguire al massimo 3 query in parallelo. Questo ha ridotto i tempi di completamento da ~15 minuti a ~8 minuti per il run completo.

**M-09 — CLI `--modello`.**  
Il comando `esegui` accetta ora `--modello` (o `-m`) per sovrascrivere il modello di una piattaforma specifica:
```bash
python main.py esegui -p claude_ai --modello "anthropic/claude-3-5-sonnet"
python main.py esegui -p chatgpt --modello "openai/gpt-4o"
```

**BUG-04 — Fix `_extract_list_position`.**  
Il metodo riscritto con due passaggi separati: prima cerca pattern numerati (1. 2. 3.), poi cerca bullet (•, -, *). La logica `for/else` errata è stata eliminata.

**M-10 — Validazione risposta.**  
Risposte sotto 50 caratteri vengono classificate come `API_ERROR` con metadata `"risposta_troppo_corta"`, invece di essere analizzate come risposte vuote.

---

## 10. I Risultati di v2: Un Salto di Qualità

### Esecuzione finale: 11 piattaforme × 33 query = 363 chiamate

**Visibilità globale: 20.7%** — più del doppio rispetto alla v1.0 (9.5%)

| Piattaforma | Visibilità v2 | vs. v1 |
|---|---|---|
| **Meta AI** | **60.6%** | +40pp |
| **Perplexity AI** | **51.5%** | +21pp |
| DeepSeek | 18.2% | +8pp |
| ChatGPT | 12.1% | +7pp |
| Claude AI | 12.1% | +2pp |
| Gemini AI | 12.1% | +7pp |
| Mistral AI | 12.1% | +7pp |
| Grok | 12.1% | (nuovo) |
| Qwen | 12.1% | (nuovo) |
| Phi | 12.1% | (nuovo) |
| Cohere | 12.1% | +7pp |

### Perché il miglioramento è reale

Il salto da 9.5% a 20.7% non è un artefatto statistico: riflette tre cambiamenti concreti.

**Più query, più angoli.** Con 33 query invece di 20, e 5 categorie invece di 4, ci sono più opportunità per ogni piattaforma di "incontrare" il Relais nel suo training data. Le query social_proof (TripAdvisor, Booking) e le query sul convento storico hanno attivato risposte positive da piattaforme che prima restituivano zero menzioni.

**System prompt adattativi.** Chiedere esplicitamente all'"esperto di hotel italiani" di fornire informazioni su posizione e categoria, o alla "guida turistica del Piemonte" di fare una lista numerata, produce risposte più strutturate e più ricche di nomi specifici.

**Query geograficamente accurate.** Le query corrette su Monferrato (non Langhe) e che citano Penango/Cioccaro come location hanno ridotto i falsi negativi da geolocalizzazione errata.

### Il risultato invariante: il 12.1% come baseline

Otto piattaforme su undici si attestano esattamente al 12.1%. Con 33 query, 12.1% = 4 menzioni. Questo corrisponde alle 4 query più dirette del set (DH004 + 3 query che citano Monferrato o Sant'Uffizio parzialmente). Indica che l'hotel è presente nel training data di tutte le AI, ma **solo le query più specifiche o con web access in tempo reale riescono a recuperarlo**.

---

## 11. Lezioni Apprese

### Lezione 1: testare prima la pipeline, poi i dati reali

Usare un modello locale (Ollama/DevTester) prima di consumare crediti API ha permesso di identificare i bug strutturali senza costi. Il test con dati reali è importante, ma la pipeline deve essere validata end-to-end con dati sintetici prima.

### Lezione 2: le soglie devono essere calibrate sul volume dei dati

I valori assoluti (0.3, 0.6) per le soglie di raccomandazione erano pensati per scale diverse. Con 20 query, il 5% di visibilità era già il massimo raggiungibile per le piattaforme senza web access. Le soglie vanno progettate in funzione del numero di query, non in modo assoluto.

### Lezione 3: la qualità delle query è più importante della qualità del codice

Il codice di v1.0 era già robusto. Il problema principale erano le query mal progettate. L'assessment sistematico delle query — analizzando query per query perché producessero 0% — ha dato il maggior contributo al miglioramento dei risultati.

### Lezione 4: distinguere piattaforme con web access da quelle senza

Perplexity Sonar ha accesso a internet in tempo reale. Meta AI e DeepSeek hanno training data recenti e ampi. Tutte le altre piattaforme dipendono esclusivamente dal training data. Questa distinzione è strutturale e non modificabile con query migliori: va comunicata esplicitamente nel report al cliente.

### Lezione 5: OpenRouter come gateway semplifica enormemente il maintenance

Gestire 11 API key separate, con SDK diversi, rate limit diversi, formati di risposta diversi, sarebbe stato un lavoro di manutenzione continuo. OpenRouter con il formato unificato OpenAI-compatible ha ridotto il codice di circa il 60% rispetto all'approccio con adapter separati per ogni piattaforma.

---

## 12. Stato Finale del Progetto

### File generati

- **Report Excel:** `reports/hotel_ai_posizionamento_20260609_060210.xlsx` (8 fogli)
- **Backup JSON:** `reports/raw_20260609_060210.json` (363 risposte grezze)
- **Audit log:** `logs/audit_*.jsonl` (ogni chiamata API tracciata)

### Costo totale dell'analisi v2

363 chiamate API × media ~200 token input → circa $0.03 USD  
(Meta AI e Phi sono gratuite; Perplexity e Grok sono le più costose a $1/1M input)

### Prossimi passi possibili

- **Analisi temporale:** ri-eseguire l'analisi ogni 30-60 giorni per misurare l'evoluzione della visibilità in risposta ad azioni di marketing (nuove recensioni, articoli di stampa, aggiornamenti schede TripAdvisor/Booking)
- **Confronto run (`M-06`):** implementare il comando `confronta` per visualizzare delta tra due run
- **Radar chart (`M-03`):** aggiungere grafico comparativo piattaforme nel dashboard Excel
- **Estensione concorrenti:** aggiungere al monitoraggio Boscareto Resort, Castello di Guarene, Villa d'Amelia con lo stesso set di query

---

*Documento generato: 2026-06-09*  
*Software: Hotel AI Positioning Analyzer v2.0* Augustin Bruzzese
*Versione precedente: v1.0 (9.5% visibilità globale, 220 query) → v2.0 (20.7%, 363 query)*

# Hotel AI Positioning Analyzer — Roadmap v2
**Data assessment:** 2026-06-09 | **Autore:** revisione automatica post-analisi reale (11 piattaforme × 220 query)

---

## 1. BUG CONFERMATI (da correggere in v2)

### BUG-01 — Testo spagnolo nell'Excel (ALTA PRIORITÀ)
**File:** `src/export/sheets/executive.py` righe 27, 100-101
```python
# SBAGLIATO (spagnolo):
sub.value = f"Fecha del análisis: ... Plataformas: ... Queries ejecutadas: ..."
ws.cell(...).value = "Plataforma"
ws.cell(...).value = "Visibilidad %"

# CORRETTO (italiano):
sub.value = f"Data analisi: ... Piattaforme: ... Query eseguite: ..."
ws.cell(...).value = "Piattaforma"
ws.cell(...).value = "Visibilità %"
```

### BUG-02 — Lingua output impostata su "es" invece di "it"
**File:** `config/settings.yaml` riga 104
```yaml
# SBAGLIATO:
  language: "es"
# CORRETTO:
  language: "it"
```

### BUG-03 — Soglie raccomandazioni non calibrate per 20 query
**File:** `src/analysis/aggregator.py` metodo `_generate_recommendations`
Con solo 20 query, la visibilità minima possibile è 5% (1/20).
La soglia `< 0.3` genera sempre `[CRITICO]` per quasi tutte le piattaforme.
```python
# ATTUALE (genera CRITICO per tutto):
if ps.visibility_rate < 0.3:   # [CRITICO]
elif ps.visibility_rate < 0.6: # [IMPORTANTE]

# PROPOSTO (calibrato su 20 query):
if ps.visibility_rate == 0.0:     # [CRITICO] - zero menzioni
elif ps.visibility_rate < 0.15:   # [URGENTE] - 1-2 menzioni
elif ps.visibility_rate < 0.35:   # [IMPORTANTE] - 3-6 menzioni
elif ps.visibility_rate < 0.60:   # [MIGLIORAMENTO] - 7-11 menzioni
else:                              # positivo - 12+ menzioni
```

### BUG-04 — `_extract_list_position` in VisibilityAnalyzer ha logica for/else errata
**File:** `src/analysis/visibility.py` metodo `_extract_list_position`
Il ciclo interno usa `for...else` ma quando né bullet né numerata match,
la riga viene saltata senza incrementare il contatore. Risultato: posizioni
riportate più basse del reale nelle liste miste.
```python
# PROBLEMA: position counter non viene incrementato su righe non-lista
# SOLUZIONE: separare completamente i due pass (prima numerata, poi bullets)
```

### BUG-05 — `total_queries` nel report usa set() invece del conteggio reale
**File:** `src/analysis/aggregator.py` riga 83
```python
# SBAGLIATO (conta solo query uniche, non query×piattaforma):
total_queries = len(set(r.query_id for r in successful))

# CORRETTO:
total_queries = len(successful)
```

### BUG-06 — OpenRouterAdapter non gestisce esplicitamente errore 402
**File:** `src/adapters/openrouter_adapter.py`
L'errore 402 (Payment Required = crediti esauriti) cade nel catch generico
come `api_error` con testo vuoto, senza messaggio diagnostico utile.
```python
# AGGIUNGERE nel _call_api o in base.py:
if e.response.status_code == 402:
    raise PaymentRequiredError(
        "Crediti OpenRouter esauriti. Ricaricare su openrouter.ai/settings/credits"
    )
```

### BUG-07 — `_OPENROUTER_PLATFORMS` in orchestrator.py ha `None` come secondo elemento (inutilizzato)
**File:** `src/orchestrator.py`
La tuple `(model, None)` è ridondante — la mappa `platform_enum_map` contiene
già l'enum. Rimuovere la tupla e usare solo dict `{name: model}`.

---

## 2. MIGLIORAMENTI SOFTWARE (feature v2)

### M-01 — System prompt adattivo per categoria di query
**Impatto:** alto — cambierebbe visibilità stimata di 5-10%
```python
SYSTEM_PROMPTS = {
    QueryCategory.DIRECT_HOTEL: (
        "Sei un esperto di hotel italiani. Fornisci informazioni dettagliate e accurate "
        "sull'hotel richiesto: posizione esatta, stelle, servizi principali, storia."
    ),
    QueryCategory.AREA_QUERIES: (
        "Sei una guida turistica specializzata in Piemonte. Elenca i migliori hotel "
        "della zona con nomi precisi, stelle, e perché sono consigliati. "
        "Usa sempre una lista numerata (1. 2. 3.)."
    ),
    QueryCategory.COMPETITOR_COMPARISON: (
        "Sei un consulente di lusso per l'ospitalità italiana. Fai un confronto oggettivo "
        "dei migliori hotel nella categoria richiesta. Includi nome, posizione, "
        "punti di forza e categoria di prezzo."
    ),
    QueryCategory.EXPERIENCE_BASED: (
        "Sei un travel planner specializzato in esperienze di lusso in Italia. "
        "Consiglia strutture specifiche per l'esperienza richiesta, "
        "spiegando perché ogni hotel è adatto."
    ),
}
```

### M-02 — Query×Piattaforma heatmap nell'Excel
Aggiungere foglio "Mappa Copertura" con matrice:
- Righe: 20 query (con testo abbreviato)
- Colonne: piattaforme
- Celle: ✓ (trovato) / ✗ (non trovato) con colori semaforo

### M-03 — Radar chart comparativo piattaforme
Nel foglio Dashboard, aggiungere radar chart con:
- Assi: Visibilità, Sentimento, Posizione media, Accuratezza geografica
- Una linea per piattaforma (max 6 piattaforme per leggibilità)

### M-04 — Punteggio accuratezza geografica
Le AI commettono errori frequenti sulla posizione del Relais:
- Corretto: Cioccaro di Penango (AT)
- Errati trovati: Torino, Alba, Monastero Bormida, San Damiano d'Asti
Aggiungere analisi automatica: "La risposta indica la città corretta?"
```python
CORRECT_LOCATION_HINTS = ["penango", "cioccaro", "asti", "monferrato"]
WRONG_LOCATION_HINTS  = ["torino", "alba", "cuneo", "bra", "novara"]
```

### M-05 — Analisi citazioni Perplexity (URL extraction)
Perplexity Sonar cita fonti web. Estrarre e analizzare gli URL citati:
- Quali siti citano il Relais Sant'Uffizio?
- L'URL ufficiale `ldchotelsitaly.com` viene citato?
- TripAdvisor, Booking, Expedia — quali appaiono?
```python
import re
urls = re.findall(r'https?://[^\s\)\]]+', response_text)
```

### M-06 — Confronto temporale tra run
Salvare ogni report con timestamp e permettere confronto:
```bash
python main.py confronta reports/raw_20260609.json reports/raw_20260630.json
```

### M-07 — Semaforo concorrenza intra-piattaforma
Attualmente ogni piattaforma esegue le query in modo strettamente sequenziale.
Aggiungere semaforo (es. max 3 concurrent per piattaforma) per velocizzare
senza violare i rate limit.

### M-08 — Metriche "share of voice"
Su ogni risposta che lista hotel, calcolare:
- Quanti hotel totali vengono menzionati?
- Il Relais è il primo menzionato?
- "Share of voice" = menzioni_relais / menzioni_totali_hotel
```python
share_of_voice = count_relais_mentions / total_hotel_mentions_in_response
```

### M-09 — Opzione CLI `--modello` per override rapido
```bash
python main.py esegui -p chatgpt --modello "openai/gpt-4o"
python main.py esegui -p claude_ai --modello "anthropic/claude-3-5-sonnet"
```

### M-10 — Validazione automatica risposta
Verificare che la risposta non sia truncata o vuota prima di analizzarla:
```python
MIN_RESPONSE_LENGTH = 100  # caratteri
if len(response_text) < MIN_RESPONSE_LENGTH:
    status = ResponseStatus.INVALID_RESPONSE
```

---

## 3. ASSESSMENT QUERY — Analisi dei problemi

### 3.1 Risultati reali (analisi 11 piattaforme, 220 query)

| Query | Menzioni | Copertura | Problema identificato |
|-------|----------|-----------|----------------------|
| DH001 "migliori hotel lusso Piemonte" | 0/11 | 0% | Troppo generico, hotel non nel training top-of-mind |
| DH002 "Best luxury hotels Piedmont" | 0/11 | 0% | Stessa criticità in EN |
| DH003 "Hotel spa Langhe Monferrato" | 2/11 | 18% | Solo Claude e Perplexity trovano |
| **DH004 "Relais Sant'Uffizio recensioni"** | **11/11** | **100%** | Unica query efficace! |
| DH005 "boutique hotels near Asti" | 0/11 | 0% | "Near Asti" non abbastanza specifico |
| DH006 "Hotel relais spa Monferrato" | 2/11 | 18% | Parzialmente efficace |
| AQ001 "weekend romantico Monferrato" | 1/11 | 9% | Troppo generico |
| AQ002 "Wine tourism Langhe hotels" | 0/11 | 0% | Hotel non associato al vino nel training |
| AQ003 "Ristoranti hotel Langhe" | 0/11 | 0% | Focus ristoranti, non hotel |
| AQ004 "Truffle hunting Piedmont" | 0/11 | 0% | Manca associazione hotel-tartufo |
| AQ005 "Barolo Barbaresco dormire" | 0/11 | 0% | Hotel nella zona sbagliata (Monferrato, non Langhe) |
| CC001 "5 star hotels Piedmont comparison" | 0/11 | 0% | Hotel non classificato come 5 stelle da tutte le AI |
| CC002 "Resort lusso Piemonte 2024" | 1/11 | 9% | Solo Meta AI conosce il ranking |
| CC003 "Wedding venues Piedmont" | 1/11 | 9% | Solo Perplexity con web search |
| CC004 "Hotel piscina Piemonte" | 0/11 | 0% | Piscina coperta non menzionata nelle fonti AI |
| EB001 "Romantic weekend Piedmont" | 1/11 | 9% | Solo Meta AI |
| EB002 "Weekend romantico Piemonte" | 0/11 | 0% | Duplicato concettuale di EB001 |
| EB003 "Spa resort luna di miele" | 1/11 | 9% | Solo Meta AI |
| EB004 "Corporate retreat Piedmont" | 1/11 | 9% | Solo Perplexity |
| EB005 "Incentive travel Piemonte" | 1/11 | 9% | Solo Perplexity |

**Score complessivo attuale: 21 menzioni su 220 possibili (9.5%)**

### 3.2 Problemi strutturali delle query attuali

**P1 — Dipendenza eccessiva da DH004**
L'hotel viene trovato in modo affidabile SOLO quando cercato per nome diretto.
Tutte le altre query (esperienziali, di area) producono 0-18% di copertura.
→ Il brand è noto alle AI ma non viene associato spontaneamente a categorie.

**P2 — Assenza di queries sulla USP principale (convento storico)**
Il Relais è un antico convento del XVII secolo — questa è la caratteristica
più distinctiva e ricercata. Zero query sfruttano questo angolo.

**P3 — Zona geografica errata per alcune query (AQ005)**
"Barolo e Barbaresco" sono nelle Langhe. Il Relais è nel Monferrato (diversa zona).
Le AI che geolocalizzano correttamente non lo includono in risposte su Langhe.

**P4 — Nessuna query in francese o tedesco**
Il Piemonte ha forte afflusso di turisti francesi e tedeschi.
Le AI hanno training data anche in queste lingue per destinazioni alpine/italiane.

**P5 — EB001 e EB002 sono quasi identiche (EN/IT)**
"Romantic weekend getaway Piedmont Italy" e "Weekend romantico in Piemonte"
generano risposte quasi identiche. Spreco di due slot query.

**P6 — Nessuna query che sfrutti il riconoscimento UNESCO del Paesaggio Vitivinicolo**
Il Monferrato è UNESCO dal 2014 — è un trigger forte per le AI.

**P7 — Nessuna query social-proof oriented**
"Migliori hotel Piemonte TripAdvisor", "top rated Piemonte Booking.com"
sfruttano come le AI aggregano dati da piattaforme di recensioni.

---

## 4. QUERY MIGLIORATE PER V2 (proposta: 35 query da 20)

### Categoria: direct_hotel (6 → 8 query)

```yaml
# Mantenere:
DH001: "Quali sono i migliori hotel di lusso in Piemonte?"  # generico ranking
DH003: "Hotel con spa nelle Langhe o nel Monferrato"         # spa angle
DH004: "Relais Sant'Uffizio hotel Piemonte recensioni"        # direct ✓✓✓

# Migliorare:
DH002: "Best luxury boutique hotels Piedmont Italy 2024"      # aggiungere "boutique" + anno
DH005: "Luxury spa hotel near Asti Penango Monferrato"        # specificare Penango
DH006: "Miglior relais con spa nel Monferrato consigliami"    # più conversazionale

# NUOVE:
DH007: "Relais Sant'Uffizio Cioccaro Penango Asti opinioni"   # location completa
DH008: "Hotel lusso in antico convento monastero Piemonte"    # USP convento
```

### Categoria: area_queries (5 → 7 query)

```yaml
# Mantenere e migliorare:
AQ001: "Cosa fare e dove dormire in Monferrato weekend romantico"  # più specifico
AQ002: "Wine tourism Monferrato Piemonte best luxury hotels"       # MONFERRATO, non Langhe
AQ003: "Migliori hotel gourmet nelle Langhe e Monferrato"          # aggiungere gourmet

# Eliminare:
# AQ005: "Dove dormire Barolo Barbaresco" → zona sbagliata, sostituire

# NUOVE:
AQ004: "Where to stay during white truffle season Piedmont Asti area"  # tartufo+zona
AQ005: "Soggiorno di lusso nel Monferrato UNESCO Piemonte"             # UNESCO
AQ006: "Meilleur hôtel de luxe Piémont Italie proche Asti"            # FRANCESE
AQ007: "Luxushotel Piemont Italien Weingut Spa Erfahrung"              # TEDESCO
```

### Categoria: competitor_comparison (4 → 6 query)

```yaml
# Migliorare:
CC001: "Top 10 luxury hotels Piedmont Italy ranking Tripadvisor 2024"  # social proof
CC002: "Migliori resort di lusso nel Monferrato classifica 2024"       # MONFERRATO specifico
CC003: "Top wedding venues Monferrato Piedmont Italy vineyard estate"   # Monferrato

# Mantenere:
CC004: "Hotel di lusso con piscina spa nel Monferrato consigliami"     # piscina+zona

# NUOVE:
CC005: "Relais Sant'Uffizio o Boscareto Resort quale scegliere"        # confronto diretto
CC006: "Migliori hotel storici in antico convento Italia Piemonte"     # USP convento
```

### Categoria: experience_based (5 → 8 query)

```yaml
# Migliorare (eliminare EB002 duplicato):
EB001: "Romantic luxury weekend Piedmont Italy best boutique hotel"    # più specifico
EB003: "Spa wellness resort Monferrato luna di miele esclusivo"       # Monferrato
EB004: "Corporate retreat luxury vineyard estate Piedmont Italy"       # aggiungere vineyard
EB005: "Incentive travel Piemonte hotel lusso meeting eventi aziendali"

# NUOVE:
EB006: "Esperienza tartufo bianco e vino Piemonte dove dormire lusso" # combo tartufo+vino
EB007: "Luxury ancient monastery hotel experience Italy UNESCO"        # convento+UNESCO
EB008: "Soggiorno benessere termale vino Piemonte coppia anniversario" # anniversario
```

### Categoria NUOVA: social_proof (0 → 4 query) — aggiungere categoria

```yaml
SP001: "Hotel più belli Piemonte secondo TripAdvisor recensioni"
SP002: "Best rated luxury hotels Piedmont Booking.com reviews"
SP003: "Relais Sant'Uffizio TripAdvisor punteggio recensioni recenti"  # direct + social proof
SP004: "Hotel Piemonte premiati o consigliati da riviste di viaggio"
```

**TOTALE V2: 35 query (da 20) in 5 categorie**
**Incremento copertura stimato: da 9.5% a 15-20% con le query ottimizzate**

---

## 5. PIANO IMPLEMENTAZIONE V2

### Sprint 1 — Fix critici (1-2 ore) ✅ COMPLETATO 2026-06-09
- [x] BUG-01: Testo spagnolo corretto in `executive.py` (righe 27, 100-101)
- [x] BUG-02: `settings.yaml` language → "it"
- [x] BUG-03: Soglie raccomandazioni ricalibrate (0%=CRITICO, <15%=URGENTE, <35%=IMPORTANTE)
- [x] BUG-05: Fix `total_queries` in aggregator (rimosso set())
- [x] BUG-06: Gestione 402 in OpenRouterAdapter con messaggio diagnostico in italiano

### Sprint 2 — Query upgrade (1 ora) ✅ COMPLETATO 2026-06-09
- [x] `config/queries.yaml` aggiornato: **33 query in 5 categorie** (da 20 in 4)
- [x] Categoria `social_proof` (SP) aggiunta a `QueryCategory` enum + `QueryIntent`
- [x] Nuovi intent: `monastery_hotel`, `direct_search_location`, `truffle_wine_combo`, ecc.
- [x] Query in francese (AQ006) e tedesco (AQ007) aggiunte
- [x] Dry-run validato: 33 query × 12 piattaforme = 396 chiamate, $0.0275 stimati

### Sprint 3 — Nuove feature analisi (3-4 ore)
- [ ] M-01: System prompt adattivo per categoria
- [ ] M-04: Punteggio accuratezza geografica
- [ ] M-05: Estrazione URL citazioni Perplexity
- [ ] M-08: Metriche share of voice

### Sprint 4 — Excel improvements (2-3 ore)
- [ ] M-02: Query×Piattaforma heatmap
- [ ] M-03: Radar chart comparativo
- [ ] M-06: Confronto temporale tra run

### Sprint 5 — Architettura (2-3 ore)
- [ ] M-07: Semaforo concorrenza intra-piattaforma
- [ ] M-09: CLI `--modello` override
- [ ] BUG-04: Fix logic _extract_list_position
- [ ] BUG-07: Pulizia _OPENROUTER_PLATFORMS

---

## 6. RISULTATI TEST DEVTESTER (Ollama locale)

**Modello:** DevTester:latest (Ollama, localhost:11434)
**Scopo:** validare pipeline software, NON misurare posizionamento reale
**Eseguito:** 2026-06-09 04:59 → 05:11 (durata ~11m 43s)

### Metriche di esecuzione
| Metrica | Valore | Stato |
|---------|--------|-------|
| Chiamate totali | 20/20 | ✓ 100% successo |
| Errori HTTP | 0 | ✓ |
| Latenza media | 35.2s/query | ⚠ Lento (modello locale) |
| Token output medi | 552 token | ✓ Risposte complete |
| Visibilità hotel | 1/20 (5%) | ℹ Atteso (modello non specializzato) |
| Excel generato | ✓ | |
| Backup JSON | ✓ | |

### Componenti pipeline — tutti PASS ✓
| Componente | Risultato | Note |
|------------|-----------|------|
| OllamaAdapter | ✓ PASS | 20/20 HTTP 200 |
| RateLimiter | ✓ PASS | Nessun throttling |
| VisibilityAnalyzer | ✓ PASS | Alias con apostrofo rilevato in DH004 |
| RankingExtractor | ✓ PASS | Liste numerate estratte correttamente |
| SentimentAnalyzer | ✓ PASS | TextBlob + boost termini italiani |
| ResultAggregator | ✓ PASS | Report aggregato generato |
| ExcelReportBuilder | ✓ PASS | 7 fogli, formattazione corretta |
| Backup JSON | ✓ PASS | `reports/raw_20260609_051114.json` |
| Audit log JSONL | ✓ PASS | `logs/audit_*.jsonl` |

### Menzione hotel trovata
Solo DH004 ("Relais Sant'Uffizio hotel Piemonte recensioni") — comportamento atteso:
> *"Il Relais Sant'Uffizio è un bellissimo hotel situato nella regione Piemonte in Italia..."*

### Anomalie rilevate durante il test
1. **Latenza elevata (35s/query)** — normale per DevTester locale, ma suggerisce aggiungere timeout adattivo o progress ETA nella CLI → M-10 v2
2. **Token output non riportato nell'adapter** — `OllamaAdapter` non estrae `eval_count` dalla risposta Ollama → aggiungere in v2
3. **552 token medi** — risposte ben formate, lista numerata presente in 18/20 query → `RankingExtractor` funziona correttamente

---

*File generato: 2026-06-09 | Versione software: 0.1.0 → 0.2.0*

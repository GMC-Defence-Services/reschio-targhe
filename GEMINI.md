# GEMINI.md — Progetto Controllo Targhe Castello di Reschio (GMC Defence)

## 1. Contesto e Ruolo
- Progetto locale per la generazione della web app di controllo accessi veicoli di Castello di Reschio.
- Rispondi sempre in italiano, in stile diretto, tecnico e conciso (Zero-Noise).

## 2. Regole di Sicurezza e Privacy (Vincolanti)
- **Zero dati in chiaro:** Nessuna targa, nominativo, villa/stanza o abilitazione Parcheggio `-3` deve mai comparire in chiaro nel codice sorgente di `dist/index.html`. Tutti i record devono essere cifrati in AES-256-GCM.
- **Protezione sorgenti:** Non includere mai i file delle cartelle `input/`, `log_aggiornamenti/` o `operatori.json` nei commit Git. Verifica sempre `.gitignore` prima di ogni operazione Git.
- **UI solo ricerca mirata:** L'interfaccia utente non deve mai mostrare elenchi, tabelle complete o suggerimenti autocomplete delle targhe. Risultato visibile solo a fronte di ricerca esatta/mirata dopo autenticazione operatore (minimo 3 caratteri).

## 3. Flusso di Aggiornamento da Excel
- Usa esclusivamente script Python (`pandas` / `openpyxl`) per leggere e confrontare i file Excel in `input/corrente/` e `input/archivio/`.
- Prima di rigenerare `dist/index.html`, genera sempre un report delle differenze (targhe aggiunte, modificate, sospese, revocate/obsolete) e **chiedi conferma esplicita** all'utente.

## 4. Specifiche Tecniche Estratte da Legacy Dashboard e File Excel

### A. Struttura Colonne File Excel (`input/corrente/`)
1. **Reschio_296_revocate_con_nominativi.xlsx**:
   `['Task Name', 'Status', 'Targa', 'Nominativo', 'Parcheggio -3', 'Note di revisione']`
2. **Reschio_323_targhe_vecchie.xlsx**:
   `['Task Name', 'Status', 'Targa', 'Nominativo', 'Codice', 'Bollino', 'Marca', 'Modello', 'Colore', 'Ruolo', 'Reparto', 'Parcheggio -3', 'Targa vecchia', 'Verifica obbligatoria', 'Start Date', 'Due Date', 'Note di revisione']`
3. **Reschio_importazione_pilota_302.xlsx**:
   `['Task Name', 'Task Type', 'Status', 'Targa', 'Nominativo', 'Codice', 'Bollino', 'Marca', 'Modello', 'Colore', 'Ruolo', 'Reparto', 'Parcheggio -3', 'Start Date', 'Due Date', 'Note di revisione']`

### B. Regole Semaforiche e Stati (`legacy_dashboard.html`)
- **ATTIVO (Verde)**: `st == "attivo"`, data di validità (`Due Date`) non scaduta, nessun flag di verifica obbligatoria. Sbarra alzata (`SBARRA ALZATA`).
- **SOSPESO / VERIFICA (Arancione/Giallo)**: `st == "sospeso"`, `Verifica obbligatoria == 1`, oppure autorizzazione scaduta (`Due Date < oggi`). Sbarra in attesa di controllo (`ATTENDERE CONTROLLO`).
- **REVOCATO / NON CENSITO (Rosso)**: `st == "revocato"` o targa assente nel registro. Sbarra chiusa (`SBARRA CHIUSA` / `ACCESSO NEGATO`).

### C. Regole Parcheggio -3
- Gestito dal campo booleano `Parcheggio -3` (`p3`).
- Se attivo (`1`), mostra l'indicazione `PARCHEGGIO RISERVATO -3: AUTORIZZATO` con evidenza visiva dedicata.
- Se non autorizzato (`0`), mostra `PARCHEGGIO RISERVATO -3: NON AUTORIZZATO`.

### D. UI, Stile e Funzionalità
- **Tema**: Supporto Dark/Light mode tramite variabili CSS (`:root` e `[data-theme="light"]`).
- **Privacy & Ricerca**: Richiesta inserimento di almeno 3 caratteri nella barra di ricerca. Nessun elenco completo esposto. Dropdown di selezione rapida (max 12 risultati).
- **Formattazione Targhe**: Formato targa UE con banda blu e stemma "I" (`-- N --`).
- **Timer di Sicurezza**: Pulizia automatica dei dati visualizzati dopo 60 secondi di inattività.
- **Pannello Admin**: Accesso protetto da PIN (`RESCHIO2026`) per inserimento, modifica, revoca record, backup JSON e generazione HTML incorporato.

## 5. Conferme Obbligatorie
- Chiedi conferma esplicita prima di: sovrascrivere `dist/index.html`, revocare/modificare credenziali in `operatori.json`, eseguire `git commit` o `git push`.

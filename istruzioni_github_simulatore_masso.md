# Guida GitHub – Repository Simulatore Caduta Massi

Questa guida raccoglie i comandi essenziali per creare, aggiornare e gestire il repository GitHub dedicato al **Simulatore Caduta Massi** (`simulatore_masso_65_rev4.py`) e al suo tool di preparazione dei profili (`costruttore_csv_simulatore.py`).

*(Nota: il progetto `metodo_coni_2d_1.py` viene mantenuto separato in un altro repository).*

## 1. Struttura consigliata della cartella di progetto

Prima di caricare i file su GitHub, assicurati che nella cartella locale del progetto siano presenti **solo** i sorgenti, i file di esempio sintetici e la documentazione (senza i CSV dei casi reali e senza cartelle temporanee di build):

```
simulatore-caduta-massi/
├── simulatore_masso_65_rev4.py
├── costruttore_csv_simulatore.py
├── esempio_simulatore_masso.csv
￼Attiva
￼
￼
LIVE
03:14:51
￼
Chat
￼
D&R
￼
Mano
￼
Reazioni
￼
Altro
￼
Webcam
￼
￼
Microfono
￼
￼
Condividi
￼
Abbandona
Registrazione e trascrizione
￼
Avviata automaticamente in base alle impostazioni dell'orga
├── esempio_costruttore_csv.csv
├── README.md
├── ISTRUZIONI_GITHUB.md
├── requirements.txt
└── .gitignore

```

## 2. File `.gitignore` consigliato

Crea un file chiamato `.gitignore` nella cartella del progetto per escludere automaticamente eseguibili pesanti, log di simulazione, ambienti virtuali ed eventuali file dati reali non destinati al repository pubblico:

```
# Ambienti virtuali Python
.venv/
venv/
env/

# Cache Python
__pycache__/
*.py[cod]
*$py.class

# Build PyInstaller (file .exe / binari e cartelle temporanee)
build/
dist/
*.spec

# Log di debug e output temporanei
debug_simulazione_*.log
output_simulazione*.csv

# File di sistema
.DS_Store
Thumbs.db

```

## 3. Primo caricamento del repository su GitHub

1. **Crea il repository su GitHub:**

   * Vai su [github.com](https://github.com) → **New repository**.

   * Assegna un nome dedicato (es. `simulatore-caduta-massi`), scegli **Public** o **Private** e **non** spuntare *Add a README file* (dato che hai già i file locali).

   * Copia l'URL del repository (es. `https://github.com/tuo-utente/simulatore-caduta-massi.git`).

2. **Inizializza Git nella cartella locale e carica i file:**
   Apri il terminale (su Ubuntu o PowerShell/Git Bash su Windows) dentro la cartella del progetto ed esegui:

   ```
   git init
   git branch -M main
   git add .
   git commit -m "Primo commit: simulatore masso rev4, costruttore CSV e file di esempio"
   git remote add origin https://github.com/tuo-utente/simulatore-caduta-massi.git
   git push -u origin main
   
   ```

*(Nota: se è la prima volta che usi Git su quel PC, imposta prima nome ed email con `git config --global user.name "Tuo Nome"` e `git config --global user.email "tua@email.it"`).*

## 4. Flusso quotidiano per salvare gli aggiornamenti

Ogni volta che modifichi uno script o aggiorni la documentazione:

```
# 1. Controlla quali file sono stati modificati o aggiunti (verifica che non ci siano CSV reali)
git status

# 2. Aggiungi i file modificati
git add simulatore_masso_65_rev4.py costruttore_csv_simulatore.py

# 3. Crea un punto di salvataggio con un messaggio chiaro
git commit -m "Aggiornamento parametri simulatore masso rev4"

# 4. Invia le modifiche su GitHub
git push

```

## 5. Lavorare su due PC (Windows Portable + Ubuntu)

Se sviluppi sia su **Ubuntu** sia su **Windows**, usa questo flusso per mantenere sincronizzato il lavoro:

1. **Prima di iniziare a lavorare** su un PC, scarica sempre le ultime modifiche:

   ```
   git pull origin main
   
   ```

2. **Quando hai finito**, salva e carica:

   ```
   git add .
   git commit -m "Descrizione delle modifiche"
   git push origin main
   
   ```

## 6. Pubblicare gli eseguibili (`.exe` / binari Ubuntu) tramite GitHub Releases

Poiché `.gitignore` esclude `dist/` e `build/` per mantenere il repository leggero:

1. Genera l'eseguibile in locale con PyInstaller (ad esempio `simulatore_masso_65_rev4.exe` e `costruttore_csv_simulatore.exe`).

2. Vai su GitHub nel repository `simulatore-caduta-massi` → scheda **Releases** (a destra) → **Draft a new release**.

3. Crea un tag di versione (es. `v1.0-rev4`), scrivi le note di rilascio e trascina direttamente i file `.exe` (o gli archivi `.zip`) nell'area **Attach binaries**.

4. Clicca su **Publish release**.

## 7. Comandi utili di emergenza

| Obiettivo | Comando | 
| ----- | ----- | 
| Vedere la cronologia dei commit | `git log --oneline -n 10` | 
| Annullare modifiche non ancora committate su un file | `git checkout -- nome_file.py` | 
| Rimuovere dal tracciamento Git un file aggiunto per errore | `git rm --cached nome_file` | 
| Cambiare l'URL del repository remoto | `git remote set-url origin NUOVO_URL` | 

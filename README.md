# Simulatore Caduta Massi 2D (`v65_rev4`)

Simulatore stocastico 2D (Monte Carlo) per l'analisi delle traiettorie di caduta massi su versante naturale o antropizzato, corredato da uno strumento grafico dedicato per la preparazione dei profili topografici e litologici a partire dai dati esportati da **QGIS Profile Tool**.

ATTENZIONE. SOFTWARE COMPLETAMENTE GENERATO DA GEMINIAI DA USARE SOLO A TITOLO SPERIMENTALE E PER GIOCO, NON PER CASI REALI E PER QUESTIONI DI SICUREZZA
---

## Caratteristiche Principali

* **Motore Fisico Ibrido (`simulatore_masso_65_rev4.py`):**
  * Simula l'alternanza dinamica tra **volo balistico (saltazione)** e **rotolamento/strisciamento** lungo profili interpolati tramite *Cubic Spline*.
  * Gestisce due geometrie di blocco (**Sfera** e **Prisma** con dimensioni variabili $L \times H \times P$), tenendo conto del momento d'inerzia, della resistenza aerodinamica e del fattore di forma/spigolosità nel rotolamento.
  * Include meccanismi di **rilancio in saltazione** per distacco su convessità topografiche, rotture di pendio e urto contro macro-asperità.
  * Calcola l'energia cinetica totale (traslazionale + rotazionale), l'energia potenziale e il **runout al 95° percentile** in conformità alle **NTC 2018**, generando istogrammi statistici, report CSV e log di debug automatici.

* **Costruttore Profili e Terreni (`costruttore_csv_simulatore.py`):**
  * Importa direttamente file esportati da **QGIS Profile Tool** (`.csv`, `.txt`, `.tsv`, `.dat`) gestendo automaticamente separatori, virgole decimali e intestazioni.
  * Permette di selezionare gruppi di punti (da tabella o per fasce di distanza $X$ / quota $Y$) e assegnare rapidamente la litologia/copertura tramite menu a tendina con coefficienti di restituzione normale ($r$) e tangenziale ($e_t$) preimpostati e personalizzabili.
  * Esporta il profilo nel formato `x,y,r,et` pronto per il simulatore.

---

## Struttura del Repository

```text
simulatore-caduta-massi/
├── simulatore_masso_65_rev4.py     # Applicazione principale di simulazione Monte Carlo
├── costruttore_csv_simulatore.py   # Utility GUI per creare CSV x,y,r,et da QGIS Profile Tool
├── esempio_simulatore_masso.csv    # Profilo sintetico pronto (x, y, r, et) per testare il simulatore
├── esempio_costruttore_csv.csv     # Profilo grezzo sintetico (Distanza_m, Quota_m) per testare il costruttore
├── ISTRUZIONI_GITHUB.md            # Guida alla gestione del repository e delle release
├── README.md                       # Documentazione del progetto
└── .gitignore                      # Esclusione file temporanei, log e build locali
```

---

## Requisiti e Installazione

Il software richiede **Python 3.10+** e le seguenti librerie:

* `numpy`
* `pandas`
* `scipy`
* `matplotlib`
* `PyQt5`

### Installazione rapida tramite ambiente virtuale

**Su Ubuntu / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install numpy pandas scipy matplotlib PyQt5
```

**Su Windows (Prompt dei comandi / PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install numpy pandas scipy matplotlib PyQt5
```

---

## Guida Rapida all'Uso

### 1. Preparazione del profilo topografico e litologico
1. Avvia il costruttore profili:
   ```bash
   python costruttore_csv_simulatore.py
   ```
2. Clicca su **1. Importa Profile Tool / CSV** e seleziona il file esportato da QGIS (puoi provare subito con `esempio_costruttore_csv.csv`).
3. Seleziona i tratti del versante nella tabella o tramite le fasce **X [min..max]** / **Quota Y [min..max]`, scegli il tipo di terreno dal menu a tendina (es. *Roccia sana*, *Detrito grossolano*, *Bosco misto a detrito*) ed eventualmente affina i valori di $r$ ed $e_t$.
4. Clicca su **2. Esporta CSV Simulatore** per generare il file `x,y,r,et`.

### 2. Esecuzione della simulazione
1. Avvia il simulatore:
   ```bash
   python simulatore_masso_65_rev4.py
   ```
2. Clicca su **Carica Pendio da CSV** e carica `esempio_simulatore_masso.csv` (oppure il CSV appena esportato).
3. Imposta il numero di lanci Monte Carlo, la forma e le dimensioni dei massi e l'attrito di volvimento nel pannello laterale.
4. Clicca su **Avvia Simulazione**. Al termine puoi consultare il **Report Statistico NTC** (distribuzione dei punti di arresto e 95° percentile) ed esportare i risultati completi con **Salva Dati Output CSV**.

---

## Creazione Eseguibile Standalone (PyInstaller)

Per generare un eseguibile autonomo (su Windows o Linux) dentro l'ambiente Python in cui sono installate le dipendenze:

```bash
python -m PyInstaller --noconsole --clean \
  --collect-all PyQt5 \
  --hidden-import=PyQt5.sip \
  --hidden-import=matplotlib.backends.backend_qt5agg \
  simulatore_masso_65_rev4.py
```

---

## Avvertenze Tecniche

I coefficienti di restituzione e di attrito predefiniti costituiscono valori indicativi di riferimento. Nella pratica professionale i parametri geomeccanici devono sempre essere calibrati sulla base del rilievo geologico-geomorfologico di campagna, delle evidenze di arresto storiche (*campo blocchi*) e della letteratura tecnica di settore.

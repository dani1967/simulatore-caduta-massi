import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QDoubleSpinBox, QFileDialog,
    QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QSplitter, QGroupBox, QFormLayout
)
from PyQt5.QtCore import Qt

# Libreria litologica/ambientale standard per restituzione normale (r) e tangenziale (et)
# Valori indicativi tarabili liberamente dall'utente nell'interfaccia
LITOLOGIE_DEFAULT = {
    "Roccia sana / sub-affiorante (r=0.52, et=0.85)": (0.52, 0.85),
    "Roccia fratturata / gradinata (r=0.45, et=0.78)": (0.45, 0.78),
    "Detrito grossolano / ghiaione (r=0.32, et=0.68)": (0.32, 0.68),
    "Detrito fine / coltre eluvio-colluviale (r=0.25, et=0.60)": (0.25, 0.60),
    "Bosco misto a detrito (r=0.20, et=0.55)": (0.20, 0.55),
    "Bosco fitto / sottobosco su suolo (r=0.15, et=0.48)": (0.15, 0.48),
    "Fondovalle / prato / area antropizzata (r=0.28, et=0.62)": (0.28, 0.62),
}


def parse_profile_tool_file(filepath):
    """
    Legge file esportati da QGIS Profile Tool (CSV, TXT, TSV, DAT) o CSV x,y generici.
    Gestisce separatori tab/virgola/punto e virgola, virgole decimali, righe commento o senza header.
    Restituisce un DataFrame ordinato lungo x con colonne ['x', 'y'] (ed eventuali 'r', 'et' se presenti).
    """
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        righe = [r.strip() for r in f if r.strip() and not r.strip().startswith("#")]

    if not righe:
        raise ValueError("Il file selezionato è vuoto.")

    prima = righe[0]
    if "\t" in prima:
        sep = "\t"
    elif ";" in prima:
        sep = ";"
    elif "," in prima:
        sep = ","
    else:
        sep = None

    split_rows = [r.split(sep) if sep else r.split() for r in righe]

    def to_float(val):
        s = str(val).strip().strip('"').strip("'")
        if not s or s.lower() in ("nan", "null", "none", "nodata", "-9999", "-9999.0"):
            return np.nan
        if sep != "," and "," in s and "." not in s:
            s = s.replace(",", ".")
        return float(s)

    has_header = False
    for cell in split_rows[0]:
        try:
            to_float(cell)
        except ValueError:
            has_header = True
            break

    if has_header:
        headers = [c.strip().strip('"').strip("'").lower() for c in split_rows[0]]
        data_rows = split_rows[1:]
    else:
        ncols = max(len(r) for r in split_rows)
        headers = [f"col_{i}" for i in range(ncols)]
        data_rows = split_rows

    col_x = None
    col_y = None
    col_r = None
    col_et = None

    if has_header:
        for idx, h in enumerate(headers):
            if h in ("dist", "distance", "distanza", "progressiva", "prog", "len", "length") or "dist" in h:
                col_x = idx
                break
        if col_x is None:
            for idx, h in enumerate(headers):
                if h == "x":
                    col_x = idx
                    break

        for idx, h in enumerate(headers):
            if idx == col_x:
                continue
            if h in ("z", "elev", "elevation", "quota", "alt", "altitude", "height", "h") or any(
                k in h for k in ("band", "dem", "dtm", "elev", "quota")
            ):
                col_y = idx
                break
        if col_y is None:
            for idx, h in enumerate(headers):
                if idx != col_x and h == "y":
                    col_y = idx
                    break

        for idx, h in enumerate(headers):
            if h == "r":
                col_r = idx
            elif h == "et":
                col_et = idx

    if col_x is None or col_y is None:
        ncols = len(headers)
        if ncols == 2:
            col_x, col_y = 0, 1
        elif ncols >= 3:
            sample = []
            for r in data_rows[: min(15, len(data_rows))]:
                if len(r) >= ncols:
                    try:
                        sample.append([to_float(r[c]) for c in range(ncols)])
                    except ValueError:
                        continue
            arr = np.array(sample, dtype=np.float64) if sample else np.empty((0, ncols))
            if arr.shape[0] >= 3:
                prog_cands = [
                    c for c in range(ncols)
                    if abs(arr[0, c]) < 1.0 and np.all(np.diff(arr[:, c]) > 0)
                ]
                if prog_cands:
                    col_x = prog_cands[0]
                    rem = [c for c in range(ncols) if c != col_x]
                    col_y = rem[-1]
                else:
                    col_x, col_y = 0, 1
            else:
                col_x, col_y = 0, 1
        else:
            raise ValueError("Il file deve contenere almeno due colonne numeriche.")

    xs, ys, rs, ets = [], [], [], []
    for r in data_rows:
        if len(r) <= max(col_x, col_y):
            continue
        try:
            xv = to_float(r[col_x])
            yv = to_float(r[col_y])
        except ValueError:
            continue
        if np.isnan(xv) or np.isnan(yv):
            continue
        xs.append(xv)
        ys.append(yv)
        if col_r is not None and len(r) > col_r:
            try:
                rs.append(to_float(r[col_r]))
            except ValueError:
                rs.append(np.nan)
        if col_et is not None and len(r) > col_et:
            try:
                ets.append(to_float(r[col_et]))
            except ValueError:
                ets.append(np.nan)

    if len(xs) < 3:
        raise ValueError("Punti validi insufficienti nel profilo (servono almeno 3 punti).")

    df = pd.DataFrame({"x": xs, "y": ys})
    if len(rs) == len(xs) and not np.all(np.isnan(rs)):
        df["r"] = rs
    if len(ets) == len(xs) and not np.all(np.isnan(ets)):
        df["et"] = ets

    df = df.sort_values("x").drop_duplicates(subset=["x"]).reset_index(drop=True)
    return df


class CostruttoreProfiloSimulatore(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Costruttore CSV Terreni per Simulatore Masso (da QGIS Profile Tool)")
        self.resize(1380, 820)

        self.litologie = dict(LITOLOGIE_DEFAULT)
        self.df = pd.DataFrame(columns=["x", "y", "r", "et", "terreno"])

        self._init_ui()
        self._carica_demo()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter)

        # Pannello sinistro: import, assegnazione rapida per range o righe selezionate, tabella
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left.setMinimumWidth(520)

        top_btns = QHBoxLayout()
        self.btn_import = QPushButton("1. Importa Profile Tool / CSV")
        self.btn_import.setStyleSheet("font-weight: bold; padding: 6px;")
        self.btn_import.clicked.connect(self.importa_file)
        top_btns.addWidget(self.btn_import)

        self.btn_export = QPushButton("2. Esporta CSV Simulatore")
        self.btn_export.setStyleSheet("font-weight: bold; background-color: #D5F5E3; padding: 6px;")
        self.btn_export.clicked.connect(self.esporta_csv)
        top_btns.addWidget(self.btn_export)
        left_lay.addLayout(top_btns)

        # Box selezione terreno + assegnazione
        grp_assign = QGroupBox("Assegna Tipo di Terreno a un Gruppo di Coordinate")
        form_assign = QFormLayout(grp_assign)

        self.cmb_terreno = QComboBox()
        self.cmb_terreno.addItems(list(self.litologie.keys()))
        self.cmb_terreno.currentTextChanged.connect(self._sincronizza_spin_litologia)
        form_assign.addRow("Tipo di terreno:", self.cmb_terreno)

        spin_row = QHBoxLayout()
        self.spin_r = QDoubleSpinBox()
        self.spin_r.setRange(0.01, 1.00)
        self.spin_r.setSingleStep(0.01)
        self.spin_r.setDecimals(2)

        self.spin_et = QDoubleSpinBox()
        self.spin_et.setRange(0.01, 1.00)
        self.spin_et.setSingleStep(0.01)
        self.spin_et.setDecimals(2)

        spin_row.addWidget(QLabel("r:"))
        spin_row.addWidget(self.spin_r)
        spin_row.addWidget(QLabel("et:"))
        spin_row.addWidget(self.spin_et)
        form_assign.addRow("Coefficienti:", spin_row)

        self._sincronizza_spin_litologia(self.cmb_terreno.currentText())

        btn_sel_rows = QPushButton("Applica a Righe Selezionate in Tabella")
        btn_sel_rows.clicked.connect(self.applica_a_righe_selezionate)
        form_assign.addRow(btn_sel_rows)

        # Assegnazione per intervallo di X o quota Y
        range_x_row = QHBoxLayout()
        self.spin_x_min = QDoubleSpinBox()
        self.spin_x_min.setRange(-1e7, 1e7)
        self.spin_x_min.setDecimals(1)
        self.spin_x_max = QDoubleSpinBox()
        self.spin_x_max.setRange(-1e7, 1e7)
        self.spin_x_max.setDecimals(1)
        btn_x_range = QPushButton("Applica su X [min..max]")
        btn_x_range.clicked.connect(self.applica_range_x)
        range_x_row.addWidget(self.spin_x_min)
        range_x_row.addWidget(self.spin_x_max)
        range_x_row.addWidget(btn_x_range)
        form_assign.addRow("Fascia X (m):", range_x_row)

        range_y_row = QHBoxLayout()
        self.spin_y_min = QDoubleSpinBox()
        self.spin_y_min.setRange(-1e7, 1e7)
        self.spin_y_min.setDecimals(1)
        self.spin_y_max = QDoubleSpinBox()
        self.spin_y_max.setRange(-1e7, 1e7)
        self.spin_y_max.setDecimals(1)
        btn_y_range = QPushButton("Applica su Quota Y [min..max]")
        btn_y_range.clicked.connect(self.applica_range_y)
        range_y_row.addWidget(self.spin_y_min)
        range_y_row.addWidget(self.spin_y_max)
        range_y_row.addWidget(btn_y_range)
        form_assign.addRow("Fascia Quota Y (m):", range_y_row)

        btn_terzi = QPushButton("Suddivisione Rapida in 3 Terzi (Alto=Roccia, Medio=Detrito, Basso=Bosco+Detrito)")
        btn_terzi.clicked.connect(self.applica_tre_terzi_rapidi)
        form_assign.addRow(btn_terzi)

        left_lay.addWidget(grp_assign)

        # Tabella punti
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Idx", "X (m)", "Quota Y (m)", "Terreno", "r / et"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._aggiorna_evidenziazione_grafico)
        left_lay.addWidget(self.table)

        # Pannello destro: grafico interattivo
        right = QWidget()
        right_lay = QVBoxLayout(right)
        self.fig, self.ax = plt.subplots(figsize=(7, 6))
        self.canvas = FigureCanvas(self.fig)
        right_lay.addWidget(self.canvas)

        self.lbl_info = QLabel("Seleziona righe nella tabella o usa le fasce X / Quota Y per assegnare i terreni.")
        self.lbl_info.setWordWrap(True)
        right_lay.addWidget(self.lbl_info)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([600, 760])

    def _sincronizza_spin_litologia(self, nome):
        if nome in self.litologie:
            r_val, et_val = self.litologie[nome]
            self.spin_r.setValue(r_val)
            self.spin_et.setValue(et_val)

    def _carica_demo(self):
        x = np.linspace(0, 300, 61)
        y = 500 - 0.8 * x + 12 * np.sin(x / 35.0)
        self.df = pd.DataFrame({"x": x, "y": y})
        self.applica_tre_terzi_rapidi()

    def importa_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleziona file QGIS Profile Tool o CSV",
            "",
            "File Profilo (*.csv *.txt *.tsv *.dat);;Tutti i file (*)"
        )
        if not path:
            return
        try:
            df_new = parse_profile_tool_file(path)
            if "r" not in df_new.columns:
                df_new["r"] = 0.32
            if "et" not in df_new.columns:
                df_new["et"] = 0.68
            df_new["terreno"] = "Detrito grossolano / ghiaione"
            self.df = df_new.reset_index(drop=True)

            x_min, x_max = float(self.df["x"].min()), float(self.df["x"].max())
            y_min, y_max = float(self.df["y"].min()), float(self.df["y"].max())
            self.spin_x_min.setValue(x_min)
            self.spin_x_max.setValue(x_max)
            self.spin_y_min.setValue(y_min)
            self.spin_y_max.setValue(y_max)

            self._aggiorna_tutto()
            QMessageBox.information(
                self,
                "Importazione completata",
                f"Caricati {len(self.df)} punti (X: {x_min:.1f}–{x_max:.1f} m, Y: {y_min:.1f}–{y_max:.1f} m)."
            )
        except Exception as e:
            QMessageBox.critical(self, "Errore importazione", str(e))

    def _assegna_maschera(self, mask, etichetta_breve, r_val, et_val):
        if mask.sum() == 0:
            QMessageBox.warning(self, "Nessun punto", "Nessun punto del profilo rientra nella selezione.")
            return
        self.df.loc[mask, "terreno"] = etichetta_breve
        self.df.loc[mask, "r"] = float(r_val)
        self.df.loc[mask, "et"] = float(et_val)
        self._aggiorna_tutto()

    def applica_a_righe_selezionate(self):
        rows = sorted({idx.row() for idx in self.table.selectionModel().selectedRows()})
        if not rows:
            QMessageBox.information(self, "Selezione vuota", "Seleziona una o più righe nella tabella.")
            return
        mask = pd.Series(False, index=self.df.index)
        mask.iloc[rows] = True
        nome_esteso = self.cmb_terreno.currentText()
        breve = nome_esteso.split(" (")[0]
        self._assegna_maschera(mask, breve, self.spin_r.value(), self.spin_et.value())

    def applica_range_x(self):
        x1, x2 = sorted([self.spin_x_min.value(), self.spin_x_max.value()])
        mask = (self.df["x"] >= x1) & (self.df["x"] <= x2)
        nome_esteso = self.cmb_terreno.currentText()
        breve = nome_esteso.split(" (")[0]
        self._assegna_maschera(mask, breve, self.spin_r.value(), self.spin_et.value())

    def applica_range_y(self):
        y1, y2 = sorted([self.spin_y_min.value(), self.spin_y_max.value()])
        mask = (self.df["y"] >= y1) & (self.df["y"] <= y2)
        nome_esteso = self.cmb_terreno.currentText()
        breve = nome_esteso.split(" (")[0]
        self._assegna_maschera(mask, breve, self.spin_r.value(), self.spin_et.value())

    def applica_tre_terzi_rapidi(self):
        if self.df.empty:
            return
        x_min, x_max = float(self.df["x"].min()), float(self.df["x"].max())
        span = max(1e-6, x_max - x_min)
        t1 = x_min + span / 3.0
        t2 = x_min + 2.0 * span / 3.0

        # Ordina lungo discesa (quota maggiore -> minore) così il primo terzo è sempre quello più alto
        if float(self.df["y"].iloc[0]) >= float(self.df["y"].iloc[-1]):
            m1 = self.df["x"] <= t1
            m2 = (self.df["x"] > t1) & (self.df["x"] <= t2)
            m3 = self.df["x"] > t2
        else:
            m1 = self.df["x"] >= (x_max - span / 3.0)
            m2 = (self.df["x"] < (x_max - span / 3.0)) & (self.df["x"] >= (x_min + span / 3.0))
            m3 = self.df["x"] < (x_min + span / 3.0)

        self.df.loc[m1, "terreno"] = "Roccia sana / sub-affiorante"
        self.df.loc[m1, "r"] = 0.52
        self.df.loc[m1, "et"] = 0.85

        self.df.loc[m2, "terreno"] = "Detrito grossolano / ghiaione"
        self.df.loc[m2, "r"] = 0.32
        self.df.loc[m2, "et"] = 0.68

        self.df.loc[m3, "terreno"] = "Bosco misto a detrito"
        self.df.loc[m3, "r"] = 0.20
        self.df.loc[m3, "et"] = 0.55

        self._aggiorna_tutto()

    def _aggiorna_tutto(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.df))
        for i, row in self.df.iterrows():
            vals = [
                str(i),
                f"{row['x']:.2f}",
                f"{row['y']:.2f}",
                str(row["terreno"]),
                f"{row['r']:.2f} / {row['et']:.2f}"
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignCenter)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(i, c, item)
        self.table.blockSignals(False)

        self._aggiorna_evidenziazione_grafico()

    def _aggiorna_evidenziazione_grafico(self):
        self.ax.clear()
        if self.df.empty:
            self.canvas.draw()
            return

        selected_rows = {idx.row() for idx in self.table.selectionModel().selectedRows()}

        # Disegna i segmenti colorati per tipo di terreno
        for i in range(len(self.df) - 1):
            x_seg = [self.df["x"].iloc[i], self.df["x"].iloc[i + 1]]
            y_seg = [self.df["y"].iloc[i], self.df["y"].iloc[i + 1]]
            terr = self.df["terreno"].iloc[i]

            if "Roccia" in terr:
                col = "#7F8C8D"
            elif "Detrito" in terr:
                col = "#D68910"
            elif "Bosco" in terr:
                col = "#1E8449"
            else:
                col = "#2E86C1"

            lw = 4.0 if (i in selected_rows or (i + 1) in selected_rows) else 2.5
            self.ax.plot(x_seg, y_seg, color=col, linewidth=lw)

        if selected_rows:
            sel = sorted(selected_rows)
            self.ax.scatter(
                self.df["x"].iloc[sel],
                self.df["y"].iloc[sel],
                color="red",
                s=35,
                zorder=5,
                label="Punti selezionati"
            )
            self.ax.legend(loc="best")

        self.ax.set_title("Profilo Topografico e Assegnazione Terreni (r, et)")
        self.ax.set_xlabel("Distanza X (m)")
        self.ax.set_ylabel("Quota Y (m)")
        self.ax.grid(True, linestyle=":", alpha=0.6)
        self.fig.tight_layout()
        self.canvas.draw()

        riepilogo = self.df.groupby("terreno", sort=False).agg(
            punti=("x", "count"),
            r_medio=("r", "mean"),
            et_medio=("et", "mean")
        )
        parti = [f"{idx}: {int(r['punti'])} pt (r={r['r_medio']:.2f}, et={r['et_medio']:.2f})" for idx, r in riepilogo.iterrows()]
        self.lbl_info.setText(" | ".join(parti))

    def esporta_csv(self):
        if self.df.empty:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Salva CSV per Simulatore Masso",
            "profilo_simulatore_masso.csv",
            "CSV Files (*.csv)"
        )
        if not path:
            return
        # Esporta esattamente x,y,r,et compatibile con il simulatore
        self.df[["x", "y", "r", "et"]].to_csv(path, index=False)
        QMessageBox.information(self, "Esportazione completata", f"File salvato in:\n{path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = CostruttoreProfiloSimulatore()
    win.show()
    sys.exit(app.exec_())

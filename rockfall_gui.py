# rockfall_gui.py (Versione Finale)
import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget,
    QPushButton, QHBoxLayout, QLabel, QLineEdit, QFormLayout, QFileDialog, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea, QComboBox, QSplitter
)
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QDoubleValidator, QIntValidator
import pandas as pd
import threading

# Assicurati che i file del "core" siano nella stessa directory
from rockfall_simulation_core import SimulatoreCadutaMassi
from rockfall_simulation_core_forma import SimulatoreCadutaMassiForma

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Simulatore Caduta Massi")
        self.setGeometry(100, 100, 1600, 950)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        # --- PANNELLO DI CONTROLLO (A SINISTRA) ---
        self.control_panel = QScrollArea()
        self.control_panel.setWidgetResizable(True)
        self.control_panel_content = QWidget()
        self.form_layout = QFormLayout(self.control_panel_content)
        self.control_panel.setWidget(self.control_panel_content)
        self.main_layout.addWidget(self.control_panel, 1)

        # --- SEZIONE GRAFICO E TABELLA (A DESTRA) ---
        self.display_splitter = QSplitter(Qt.Vertical)
        self.main_layout.addWidget(self.display_splitter, 3)

        # Grafico
        self.figure, self.ax = plt.subplots(figsize=(10, 8))
        self.canvas = FigureCanvas(self.figure)
        self.display_splitter.addWidget(self.canvas)

        # Tabella
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(9)
        self.table_widget.setHorizontalHeaderLabels(['ID', 'Tempo (s)', 'Pos X (m)', 'Pos Y (m)', 'Vx (m/s)', 'Vy (m/s)', 'E_cin (J)', 'E_pot (J)', 'Stato'])
        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        self.display_splitter.addWidget(self.table_widget)

        # Impostazione iniziale dello splitter
        self.display_splitter.setSizes([700, 250])

        # --- WIDGET DI INPUT ---
        self.setup_form_inputs()

        # --- BOTTONI DI AZIONE ---
        self.button_layout = QHBoxLayout()
        self.btn_start_stop = QPushButton("Avvia Simulazione")
        self.btn_start_stop.clicked.connect(self.toggle_simulation)
        self.button_layout.addWidget(self.btn_start_stop)

        self.btn_reset = QPushButton("Reset")
        self.btn_reset.clicked.connect(self.reset_simulation)
        self.button_layout.addWidget(self.btn_reset)

        self.btn_save = QPushButton("Salva Output CSV")
        self.btn_save.clicked.connect(self.save_output_csv_file)
        self.button_layout.addWidget(self.btn_save)
        
        self.form_layout.addRow(self.button_layout)

        # --- VARIABILI DI SIMULAZIONE ---
        self.simulatore = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.run_simulation_step)
        self.is_running = False
        self.pendio_data_loaded = None
        
        # Connessione per gestire il cambio di forma
        self.combo_box_forma.currentIndexChanged.connect(self.update_shape_inputs)
        self.update_shape_inputs()

    def setup_form_inputs(self):
        self.line_inputs = {}
        validator_double = QDoubleValidator()
        validator_int = QIntValidator()
        
        def add_input_row(layout, name, label, default, validator):
            line_edit = QLineEdit(str(default))
            if validator:
                line_edit.setValidator(validator)
            layout.addRow(label, line_edit)
            self.line_inputs[name] = line_edit
            return line_edit
        
        # Input comuni a tutte le simulazioni
        add_input_row(self.form_layout, 'num_massi', 'N. Massi:', 10, validator_int)
        add_input_row(self.form_layout, 'dt', 'Passo temporale (s):', 0.01, validator_double)
        add_input_row(self.form_layout, 'tempo_totale_max', 'Tempo max (s):', 50, validator_double)
        add_input_row(self.form_layout, 'x0', 'Posizione X inizio:', -5.0, validator_double)
        add_input_row(self.form_layout, 'y_iniziale_offset', 'Offset Y inizio:', 5.0, validator_double)
        
        # Pulsante per caricare il profilo
        self.btn_load_topo = QPushButton("Carica Profilo da CSV")
        self.btn_load_topo.clicked.connect(self.load_topographic_profile)
        self.form_layout.addRow(self.btn_load_topo)
        
        # Selettore Forma
        self.combo_box_forma = QComboBox()
        self.combo_box_forma.addItems(["Sferica", "Prismatica", "Lenticolare"])
        self.form_layout.addRow("Forma Masso:", self.combo_box_forma)

        # Layout e Widget per i parametri comuni a tutte le forme
        self.common_shape_widget = QWidget()
        self.common_shape_layout = QFormLayout(self.common_shape_widget)
        add_input_row(self.common_shape_layout, 'densita_min', 'Densità Min (kg/m³):', 2500, validator_double)
        add_input_row(self.common_shape_layout, 'densita_max', 'Densità Max (kg/m³):', 2800, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_attrito_volvimento_min', 'Attrito Volv. Min:', 0.01, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_attrito_volvimento_max', 'Attrito Volv. Max:', 0.05, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_drag_aria_min', 'Drag Aria Min:', 0.1, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_drag_aria_max', 'Drag Aria Max:', 0.5, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_restituzione_normale_min', 'Restituz. Normale Min:', 0.4, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_restituzione_normale_max', 'Restituz. Normale Max:', 0.6, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_restituzione_tangenziale_min', 'Restituz. Tang. Min:', 0.7, validator_double)
        add_input_row(self.common_shape_layout, 'coeff_restituzione_tangenziale_max', 'Restituz. Tang. Max:', 0.9, validator_double)
        self.form_layout.addRow(self.common_shape_widget)

        # Layout e Widget per le dimensioni specifiche di ogni forma
        self.sferica_widget = QWidget()
        self.sferica_layout = QFormLayout(self.sferica_widget)
        add_input_row(self.sferica_layout, 'volume_min', 'Volume Min (m³):', 0.5, validator_double)
        add_input_row(self.sferica_layout, 'volume_max', 'Volume Max (m³):', 2.0, validator_double)
        self.form_layout.addRow(self.sferica_widget)

        self.prismatica_widget = QWidget()
        self.prismatica_layout = QFormLayout(self.prismatica_widget)
        add_input_row(self.prismatica_layout, 'lunghezza_min', 'Lunghezza Min (m):', 1.0, validator_double)
        add_input_row(self.prismatica_layout, 'lunghezza_max', 'Lunghezza Max (m):', 2.0, validator_double)
        add_input_row(self.prismatica_layout, 'larghezza_min', 'Larghezza Min (m):', 1.0, validator_double)
        add_input_row(self.prismatica_layout, 'larghezza_max', 'Larghezza Max (m):', 2.0, validator_double)
        add_input_row(self.prismatica_layout, 'altezza_min', 'Altezza Min (m):', 1.0, validator_double)
        add_input_row(self.prismatica_layout, 'altezza_max', 'Altezza Max (m):', 2.0, validator_double)
        self.form_layout.addRow(self.prismatica_widget)

        self.lenticolare_widget = QWidget()
        self.lenticolare_layout = QFormLayout(self.lenticolare_widget)
        add_input_row(self.lenticolare_layout, 'raggio_magg_min', 'Raggio Magg. Min (m):', 1.5, validator_double)
        add_input_row(self.lenticolare_layout, 'raggio_magg_max', 'Raggio Magg. Max (m):', 2.5, validator_double)
        add_input_row(self.lenticolare_layout, 'raggio_min_min', 'Raggio Min. Min (m):', 0.5, validator_double)
        add_input_row(self.lenticolare_layout, 'raggio_min_max', 'Raggio Min. Max (m):', 1.0, validator_double)
        self.form_layout.addRow(self.lenticolare_widget)

    def update_shape_inputs(self):
        selected_shape = self.combo_box_forma.currentText()
        
        # Mostra solo il widget della forma selezionata
        self.sferica_widget.setVisible(selected_shape == 'Sferica')
        self.prismatica_widget.setVisible(selected_shape == 'Prismatica')
        self.lenticolare_widget.setVisible(selected_shape == 'Lenticolare')
        self.common_shape_widget.setVisible(selected_shape in ["Sferica", "Prismatica", "Lenticolare"])


    def parse_params(self):
        params = {}
        try:
            for name, line_edit in self.line_inputs.items():
                if line_edit.text():
                    if ',' in line_edit.text():
                        params[name] = np.array([float(x.strip()) for x in line_edit.text().split(',')])
                    else:
                        params[name] = float(line_edit.text()) if '.' in line_edit.text() or 'e' in line_edit.text() else int(line_edit.text())
            
            params['forma_blocco'] = self.combo_box_forma.currentText()
            
            # Aggiungi i dati del pendio caricati da CSV
            if self.pendio_data_loaded is not None:
                params['pendio_x'] = self.pendio_data_loaded['x'].values
                params['pendio_y'] = self.pendio_data_loaded['y'].values
                params['pendio_r_normale'] = self.pendio_data_loaded['r_normale'].values
                params['pendio_r_tangenziale'] = self.pendio_data_loaded['r_tangenziale'].values

        except (ValueError, IndexError) as e:
            QMessageBox.critical(self, "Errore di Input", f"Controlla i valori inseriti. Errore: {e}")
            return None
        return params

    def toggle_simulation(self):
        if self.is_running:
            self.timer.stop()
            self.btn_start_stop.setText("Avvia Simulazione")
            self.is_running = False
        else:
            if self.pendio_data_loaded is None:
                QMessageBox.warning(self, "Attenzione", "Devi caricare un profilo topografico da CSV prima di avviare la simulazione.")
                return
            self.start_new_simulation()

    def start_new_simulation(self):
        params = self.parse_params()
        if not params: return
        
        forma_selezionata = params.get('forma_blocco', "Sferica")
        if forma_selezionata == "Sferica":
            self.simulatore = SimulatoreCadutaMassi(params)
        else:
            self.simulatore = SimulatoreCadutaMassiForma(params)

        self.simulatore.genera_massi()
        self.update_plot()
        self.timer.start(int(self.simulatore.dt * 1000))
        self.is_running = True
        self.btn_start_stop.setText("Ferma Simulazione")

    def run_simulation_step(self):
        if self.simulatore:
            should_continue = self.simulatore.esegui_passo_simulazione()
            self.update_plot()
            if not should_continue:
                self.timer.stop()
                self.update_table()
                self.generate_summary_plots()
                self.is_running = False
                QMessageBox.information(self, "Simulazione Completata", "La simulazione è terminata.")
                self.btn_start_stop.setText("Avvia Simulazione")

    def update_plot(self):
        self.ax.clear()
        
        # Disegna il pendio se caricato
        if self.pendio_data_loaded is not None:
            self.ax.plot(self.pendio_data_loaded['x'], self.pendio_data_loaded['y'], color='brown', label='Pendio')
        
        # Disegna le tracce e i blocchi
        if self.simulatore and self.simulatore.blocchi:
            blocchi_attivi = [b for b in self.simulatore.blocchi if b.is_active]
            
            # Calcola un raggio di visualizzazione basato sui massi attivi
            max_raggio_attivi = max([b.raggio_equivalente for b in blocchi_attivi]) if blocchi_attivi else 1
            
            for blocco in self.simulatore.blocchi:
                # Disegna la traccia di caduta
                if blocco.path_history:
                    path = np.array(blocco.path_history)
                    self.ax.plot(path[:, 0], path[:, 1], color='gray', linestyle='--', linewidth=0.5, zorder=1)

                if blocco.is_active:
                    # Disegna il masso attivo
                    raggio_plot = blocco.raggio_equivalente / max_raggio_attivi * 20 + 2
                    self.ax.plot(blocco.x, blocco.y, marker='o', markersize=raggio_plot, color='gray', zorder=2)
                else:
                    # Disegna il masso fermo
                    raggio_plot = blocco.raggio_equivalente / max_raggio_attivi * 20 + 2
                    self.ax.plot(blocco.x, blocco.y, marker='o', markersize=raggio_plot, color='red', zorder=2)
                    self.ax.text(blocco.x, blocco.y, str(blocco.id_masso), fontsize=8, ha='center', va='bottom', color='black')

        self.ax.set_aspect('equal')
        self.ax.set_title("Simulazione Caduta Massi")
        self.ax.set_xlabel("Posizione Orizzontale (m)")
        self.ax.set_ylabel("Posizione Verticale (m)")
        self.ax.legend()
        self.ax.grid(True)
        self.canvas.draw()

    def reset_simulation(self):
        if self.is_running:
            self.toggle_simulation()
        self.simulatore = None
        self.pendio_data_loaded = None
        self.table_widget.setRowCount(0)
        self.ax.clear()
        self.canvas.draw()
        self.btn_start_stop.setText("Avvia Simulazione")
        # Riabilita il pulsante di caricamento
        self.btn_load_topo.setDisabled(False)

    def update_table(self):
        if not self.simulatore: return
        all_data = [d for b in self.simulatore.blocchi for d in b.output_data]
        if not all_data: return

        df = pd.DataFrame(all_data).sort_values(by=['ID_Masso', 'Tempo']).reset_index(drop=True)
        
        self.table_widget.setRowCount(len(df))
        for i, row in df.iterrows():
            for j, col_name in enumerate(df.columns):
                self.table_widget.setItem(i, j, QTableWidgetItem(f"{row[col_name]:.2f}" if isinstance(row[col_name], (int, float)) else str(row[col_name])))

    def generate_summary_plots(self):
        if not self.simulatore or not self.simulatore.blocchi: return
        summary_data = pd.Series([b.stato_finale for b in self.simulatore.blocchi]).value_counts()
        if summary_data.empty: return

        fig_summary, ax_pie = plt.subplots(figsize=(7, 7))
        ax_pie.pie(summary_data, labels=summary_data.index, autopct='%1.1f%%', startangle=140)
        ax_pie.axis('equal'); ax_pie.set_title('Distribuzione Stati Finali Massi')
        plt.tight_layout(); plt.show()

    def save_output_csv_file(self):
        if not self.simulatore or not any(b.output_data for b in self.simulatore.blocchi):
            QMessageBox.information(self, "Nessun Dato", "Nessun dato di simulazione da salvare.")
            return
        default_filename = f"simulazione_output_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv"
        fileName, _ = QFileDialog.getSaveFileName(self, "Salva Output CSV", default_filename, "CSV Files (*.csv)")
        if fileName:
            try:
                all_data = [d for b in self.simulatore.blocchi for d in b.output_data]
                df = pd.DataFrame(all_data)
                df.to_csv(fileName, index=False)
                QMessageBox.information(self, "Salvataggio Completato", f"Dati salvati in:\n{fileName}")
            except Exception as e:
                QMessageBox.critical(self, "Errore di Salvataggio", f"Si è verificato un errore durante il salvataggio: {e}")

    def load_topographic_profile(self):
        fileName, _ = QFileDialog.getOpenFileName(self, "Carica Profilo Topografico", "", "CSV Files (*.csv)")
        if fileName:
            try:
                df = pd.read_csv(fileName)
                # Verifica che le colonne necessarie siano presenti
                if not all(col in df.columns for col in ['x', 'y', 'r_normale', 'r_tangenziale']):
                    QMessageBox.critical(self, "Errore Formato", "Il file CSV deve contenere le colonne 'x', 'y', 'r_normale' e 'r_tangenziale'.")
                    return
                
                self.pendio_data_loaded = df
                self.btn_load_topo.setDisabled(True)
                # Visualizza immediatamente il profilo
                self.update_plot()
                QMessageBox.information(self, "Caricamento Completato", "Profilo topografico caricato con successo. Premi 'Avvia Simulazione' per iniziare.")

            except Exception as e:
                QMessageBox.critical(self, "Errore di Caricamento", f"Si è verificato un errore durante il caricamento del file: {e}")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_window = MainWindow()
    main_window.show()
    sys.exit(app.exec_())
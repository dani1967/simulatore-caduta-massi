import sys
import os
import random
from datetime import datetime
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget,
    QPushButton, QHBoxLayout, QLabel, QLineEdit, QFormLayout, QFileDialog, QMessageBox,
    QScrollArea, QComboBox, QSplitter, QProgressDialog
)
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QElapsedTimer
from PyQt5.QtGui import QDoubleValidator, QIntValidator
from scipy.interpolate import CubicSpline, interp1d

# --- Parametri Predefiniti ---
G_DEFAULT = 9.81
DT_DEFAULT = 0.005
TEMPO_TOTALE_MAX_DEFAULT = 300
NUM_MASSI_DEFAULT = 100
DENSITA_DEFAULT = 2700
FORMA_BLOCCO_DEFAULT = 'Prisma'
VOLUME_MIN_DEFAULT = 0.1
VOLUME_MAX_DEFAULT = 1.0
LARGHEZZA_MIN_DEFAULT = 0.5
LARGHEZZA_MAX_DEFAULT = 1.5
ALTEZZA_MIN_DEFAULT = 0.3
ALTEZZA_MAX_DEFAULT = 1.0
PROFONDITA_MIN_DEFAULT = 0.4
PROFONDITA_MAX_DEFAULT = 1.2
COEFF_ATTRITO_VOLVIMENTO_MIN_DEFAULT = 0.16
COEFF_ATTRITO_VOLVIMENTO_MAX_DEFAULT = 0.34
COEFF_DRAG_ARIA_MIN_DEFAULT = 0.8
COEFF_DRAG_ARIA_MAX_DEFAULT = 1.2
DENSITA_ARIA_DEFAULT = 1.225
COEFF_RESTITUZIONE_NORMALE_DEFAULT = 0.55
COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT = 0.75
PENDENZA_GRADI_DEFAULT = 30
X0_DEFAULT = 0
Y_INIZIALE_OFFSET_DEFAULT = 0.5
PASSO_SALVATAGGIO_OUTPUT_DEFAULT = 5.0
SOGLIA_PROFONDITA_FUORI_PENDIO_Y = 50.0


class BloccoMasso:
    def __init__(self, id_blocco, x0, y0, densita, forma, dimensioni, coeff_attrito_volvimento, coeff_drag_aria, colore=None):
        self.id = id_blocco
        self.densita = densita
        self.forma = forma
        self.dimensioni = dimensioni
        self.coeff_attrito_volvimento = coeff_attrito_volvimento
        self.coeff_drag_aria = coeff_drag_aria
        self.colore = colore if colore is not None else (random.random(), random.random(), random.random())

        self.calcola_proprieta_geometriche()

        self.posizioni_x = [x0]
        self.posizioni_y = [y0]
        self.velocita_x = [0.0]
        self.velocita_y = [0.0]
        self.angolo = [0.0]
        self.velocita_angolare = [0.0]

        self.stato_moto = 'Volo'
        self.cooldown_contatto = 0
        self.output_data = []
        self.debug_logs = []
        self.last_saved_time = -float('inf')

        self.is_active = True
        self.final_status = "In simulazione"
        self.final_time = 0.0
        self.counter_stasi_orizzontale = 0
        self.is_congelato = False
        self.num_salti = 0

    def calcola_proprieta_geometriche(self):
        if self.forma == 'Sfera':
            self.raggio = self.dimensioni[0]
            self.volume = (4 / 3) * np.pi * self.raggio**3
            self.massa = self.volume * self.densita
            self.momento_inerzia = (2 / 5) * self.massa * self.raggio**2
            self.area_frontale = np.pi * self.raggio**2
            self.dist_centro_vertice = self.raggio
        elif self.forma == 'Prisma':
            l, h, p = self.dimensioni
            self.volume = l * h * p
            self.massa = self.volume * self.densita
            self.momento_inerzia = (1 / 12) * self.massa * (l**2 + h**2)
            self.area_frontale = l * h
            self.dist_centro_vertice = np.sqrt((l / 2)**2 + (h / 2)**2)

    def get_distanza_centro_contatto(self, angolo_relativo):
        if self.forma == 'Sfera':
            return self.raggio
        elif self.forma == 'Prisma':
            l, h, _ = self.dimensioni
            return abs(l / 2 * np.sin(angolo_relativo)) + abs(h / 2 * np.cos(angolo_relativo))
        return self.dist_centro_vertice


class SimulatoreCadutaMassi:
    def __init__(self, parent_gui=None):
        self.parent_gui = parent_gui
        self.x_pendio_data = None
        self.y_pendio_data = None
        self.profilo_pendio_interpolator = None
        self.blocchi = []
        self.is_csv_loaded = False
        self.timestamp_avvio = None

        self.set_default_parameters()
        self.reset_state()

    def reset_state(self):
        self.tempo_corrente = 0.0
        self.frame_corrente = 0
        self.massi_arrestati_x = []

        if self.x_pendio_data is not None and len(self.y_pendio_data) > 0:
            self.y_riferimento_energia = min(0.0, float(np.min(self.y_pendio_data)))
        else:
            self.y_riferimento_energia = 0.0

    def set_default_parameters(self):
        self.G = G_DEFAULT
        self.DT = DT_DEFAULT
        self.TEMPO_TOTALE = TEMPO_TOTALE_MAX_DEFAULT
        self.NUM_MASSI = NUM_MASSI_DEFAULT
        self.DENSITA = DENSITA_DEFAULT
        self.FORMA_BLOCCO = FORMA_BLOCCO_DEFAULT
        self.VOLUME_MIN = VOLUME_MIN_DEFAULT
        self.VOLUME_MAX = VOLUME_MAX_DEFAULT
        self.LARGHEZZA_MIN = LARGHEZZA_MIN_DEFAULT
        self.LARGHEZZA_MAX = LARGHEZZA_MAX_DEFAULT
        self.ALTEZZA_MIN = ALTEZZA_MIN_DEFAULT
        self.ALTEZZA_MAX = ALTEZZA_MAX_DEFAULT
        self.PROFONDITA_MIN = PROFONDITA_MIN_DEFAULT
        self.PROFONDITA_MAX = PROFONDITA_MAX_DEFAULT
        self.COEFF_ATTRITO_VOLVIMENTO_MIN = COEFF_ATTRITO_VOLVIMENTO_MIN_DEFAULT
        self.COEFF_ATTRITO_VOLVIMENTO_MAX = COEFF_ATTRITO_VOLVIMENTO_MAX_DEFAULT
        self.COEFF_DRAG_ARIA_MIN = COEFF_DRAG_ARIA_MIN_DEFAULT
        self.COEFF_DRAG_ARIA_MAX = COEFF_DRAG_ARIA_MAX_DEFAULT
        self.DENSITA_ARIA = DENSITA_ARIA_DEFAULT
        self.COEFF_RESTITUZIONE_NORMALE_DEFAULT_FALLBACK = COEFF_RESTITUZIONE_NORMALE_DEFAULT
        self.COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT_FALLBACK = COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT
        self.PENDENZA_GRADI = PENDENZA_GRADI_DEFAULT
        self.PENDENZA_RAD = np.deg2rad(self.PENDENZA_GRADI)
        self.x0_sim = X0_DEFAULT
        self.y_offset_sim = Y_INIZIALE_OFFSET_DEFAULT
        self.PASSO_SALVATAGGIO_OUTPUT = PASSO_SALVATAGGIO_OUTPUT_DEFAULT
        self.x_pendio_min_csv = 0.0
        self.x_pendio_max_csv = 200.0
        self.is_csv_loaded = False

        self._crea_profilo_pendio_default()

    def set_parameters_from_dict(self, params):
        self.G = float(params.get('gravita', self.G))
        self.DT = float(params.get('passo_temporale', self.DT))
        self.TEMPO_TOTALE = float(params.get('tempo_totale', self.TEMPO_TOTALE))
        self.NUM_MASSI = int(params.get('num_massi', self.NUM_MASSI))
        self.DENSITA = float(params.get('densita', self.DENSITA))
        self.FORMA_BLOCCO = params.get('forma_blocco', self.FORMA_BLOCCO)

        if params.get('volume_min'):
            self.VOLUME_MIN = float(params['volume_min'])
        if params.get('volume_max'):
            self.VOLUME_MAX = float(params['volume_max'])
        if params.get('larghezza_min'):
            self.LARGHEZZA_MIN = float(params['larghezza_min'])
        if params.get('larghezza_max'):
            self.LARGHEZZA_MAX = float(params['larghezza_max'])
        if params.get('altezza_min'):
            self.ALTEZZA_MIN = float(params['altezza_min'])
        if params.get('altezza_max'):
            self.ALTEZZA_MAX = float(params['altezza_max'])
        if params.get('profondita_min'):
            self.PROFONDITA_MIN = float(params['profondita_min'])
        if params.get('profondita_max'):
            self.PROFONDITA_MAX = float(params['profondita_max'])

        self.COEFF_ATTRITO_VOLVIMENTO_MIN = float(params.get('attrito_volvimento_min', self.COEFF_ATTRITO_VOLVIMENTO_MIN))
        self.COEFF_ATTRITO_VOLVIMENTO_MAX = float(params.get('attrito_volvimento_max', self.COEFF_ATTRITO_VOLVIMENTO_MAX))
        self.COEFF_DRAG_ARIA_MIN = float(params.get('drag_aria_min', self.COEFF_DRAG_ARIA_MIN))
        self.COEFF_DRAG_ARIA_MAX = float(params.get('drag_aria_max', self.COEFF_DRAG_ARIA_MAX))
        self.DENSITA_ARIA = float(params.get('densita_aria', self.DENSITA_ARIA))

        if not self.is_csv_loaded:
            if params.get('coeff_restituzione_normale'):
                self.COEFF_RESTITUZIONE_NORMALE_DEFAULT_FALLBACK = float(params['coeff_restituzione_normale'])
            if params.get('coeff_restituzione_tangenziale'):
                self.COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT_FALLBACK = float(params['coeff_restituzione_tangenziale'])
            if params.get('pendenza_gradi'):
                self.PENDENZA_GRADI = float(params['pendenza_gradi'])
                self.PENDENZA_RAD = np.deg2rad(self.PENDENZA_GRADI)

        self.x0_sim = float(params.get('pos_x_iniziale', self.x0_sim))
        self.y_offset_sim = float(params.get('offset_y_iniziale', self.y_offset_sim))
        self.PASSO_SALVATAGGIO_OUTPUT = float(params.get('passo_salvataggio_output', self.PASSO_SALVATAGGIO_OUTPUT))

        if not self.is_csv_loaded:
            self._crea_profilo_pendio_default()

    def initialize_simulation_state(self):
        self.timestamp_avvio = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.reset_state()
        if self.profilo_pendio_interpolator is None:
            self._crea_profilo_pendio_default()
        self.generare_blocchi()

    def _crea_profilo_pendio_default(self):
        x_default = np.array([0.0, 200.0])
        y_default = -np.tan(self.PENDENZA_RAD) * x_default
        r_normale_default = np.array([self.COEFF_RESTITUZIONE_NORMALE_DEFAULT_FALLBACK] * 2)
        r_tangenziale_default = np.array([self.COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT_FALLBACK] * 2)
        self.set_pendio_data(x_default, y_default, r_normale_default, r_tangenziale_default)

    def set_pendio_data(self, x_data, y_data, r_normale_data, r_tangenziale_data):
        if not (len(x_data) == len(y_data) == len(r_normale_data) == len(r_tangenziale_data) and len(x_data) >= 2):
            raise ValueError("I dati del pendio devono avere la stessa lunghezza e almeno 2 punti.")

        df_temp = pd.DataFrame({
            'x': x_data, 'y': y_data, 'r': r_normale_data, 'et': r_tangenziale_data
        }).sort_values('x').drop_duplicates(subset=['x'])

        self.x_pendio_data = df_temp['x'].values.astype(np.float64)
        self.y_pendio_data = df_temp['y'].values.astype(np.float64)
        self.r_normale_pendio_data = df_temp['r'].values.astype(np.float64)
        self.r_tangenziale_pendio_data = df_temp['et'].values.astype(np.float64)

        self.profilo_pendio_interpolator = CubicSpline(
            self.x_pendio_data, self.y_pendio_data, bc_type='natural', extrapolate=True
        )

        raw_interp_r_normale = interp1d(
            self.x_pendio_data, self.r_normale_pendio_data, kind='linear', bounds_error=False,
            fill_value=(self.r_normale_pendio_data[0], self.r_normale_pendio_data[-1])
        )
        self.coeff_restituzione_normale_interpolator = lambda x: np.clip(raw_interp_r_normale(x), 0.0, 1.0)

        raw_interp_r_tangenziale = interp1d(
            self.x_pendio_data, self.r_tangenziale_pendio_data, kind='linear', bounds_error=False,
            fill_value=(self.r_tangenziale_pendio_data[0], self.r_tangenziale_pendio_data[-1])
        )
        self.coeff_restituzione_tangenziale_interpolator = lambda x: np.clip(raw_interp_r_tangenziale(x), 0.0, 1.0)

        self.x_pendio_min_csv = float(np.min(self.x_pendio_data))
        self.x_pendio_max_csv = float(np.max(self.x_pendio_data))
        self.y_riferimento_energia = min(0.0, float(np.min(self.y_pendio_data)))

    def carica_dati_csv(self, filepath):
        try:
            df = pd.read_csv(filepath)
            required_cols = ['x', 'y', 'r', 'et']
            if not all(col in df.columns for col in required_cols):
                raise ValueError(f"Il file CSV deve contenere le colonne: {', '.join(required_cols)}.")
            self.set_pendio_data(df['x'].values, df['y'].values, df['r'].values, df['et'].values)
            self.is_csv_loaded = True
            return True
        except Exception as e:
            print(f"Errore caricamento CSV: {e}")
            self.profilo_pendio_interpolator = None
            self.x_pendio_data = None
            self.y_pendio_data = None
            self.is_csv_loaded = False
            return False

    def stima_durata_calcolo(self):
        if self.x_pendio_data is None or len(self.x_pendio_data) < 2:
            return 0.0, 0

        L = float(np.max(self.x_pendio_data) - np.min(self.x_pendio_data))
        dH = float(np.max(self.y_pendio_data) - np.min(self.y_pendio_data))
        lunghezza_profilo = np.hypot(L, dH)
        sin_theta_eq = max(0.15, dH / max(1.0, lunghezza_profilo))

        t_corsa_stimato = 1.6 * np.sqrt((2.0 * lunghezza_profilo) / (self.G * sin_theta_eq)) + 5.0
        t_effettivo = min(self.TEMPO_TOTALE, t_corsa_stimato)

        step_per_blocco = t_effettivo / max(1e-6, self.DT)
        operazioni_totali = step_per_blocco * self.NUM_MASSI

        velocita_motore = 350000.0
        secondi_stimati = operazioni_totali / velocita_motore
        return secondi_stimati, int(operazioni_totali)

    def generare_blocchi(self):
        self.blocchi = []
        for i in range(self.NUM_MASSI):
            if self.FORMA_BLOCCO == 'Sfera':
                volume = random.uniform(self.VOLUME_MIN, self.VOLUME_MAX)
                raggio = (volume * 3 / (4 * np.pi))**(1 / 3)
                dimensioni = [raggio]
            elif self.FORMA_BLOCCO == 'Prisma':
                l = random.uniform(self.LARGHEZZA_MIN, self.LARGHEZZA_MAX)
                h = random.uniform(self.ALTEZZA_MIN, self.ALTEZZA_MAX)
                p = random.uniform(self.PROFONDITA_MIN, self.PROFONDITA_MAX)
                dimensioni = [l, h, p]
            else:
                raise ValueError(f"Forma blocco '{self.FORMA_BLOCCO}' non riconosciuta.")

            coeff_attrito_volvimento = random.uniform(self.COEFF_ATTRITO_VOLVIMENTO_MIN, self.COEFF_ATTRITO_VOLVIMENTO_MAX)
            coeff_drag_aria = random.uniform(self.COEFF_DRAG_ARIA_MIN, self.COEFF_DRAG_ARIA_MAX)

            blocco_temp = BloccoMasso(0, 0, 0, self.DENSITA, self.FORMA_BLOCCO, dimensioni, 0, 0)
            dist_collisione = blocco_temp.dist_centro_vertice

            x_iniziale = self.x0_sim + random.uniform(-0.5, 0.5)
            y_pendio_at_x = float(self.profilo_pendio_interpolator(x_iniziale))
            dy_dx_init = float(self.profilo_pendio_interpolator(x_iniziale, 1))
            cos_theta_init = np.cos(np.arctan(dy_dx_init))

            y_iniziale = y_pendio_at_x + (dist_collisione / max(0.2, cos_theta_init)) + self.y_offset_sim + random.uniform(0.2, 0.8)

            # Criterio di lancio: spinta iniziale verso valle (coerente con la pendenza locale) + lieve componente normale/rotazionale
            v_lancio_init = random.uniform(2.0, 4.5)
            dir_x = 1.0 if dy_dx_init <= 0.05 else np.cos(np.arctan(dy_dx_init))
            dir_y = min(-0.35, dy_dx_init * dir_x - 0.25)
            norm_dir = np.hypot(dir_x, dir_y)
            vx_init = v_lancio_init * (dir_x / norm_dir)
            vy_init = v_lancio_init * (dir_y / norm_dir)

            # Assicura un margine minimo sopra la quota del pendio alla partenza per evitare aggancio immediato
            y_min_sicurezza = y_pendio_at_x + (dist_collisione / max(0.25, cos_theta_init)) + max(0.35, self.y_offset_sim)
            y_iniziale = max(y_iniziale, y_min_sicurezza)

            blocco = BloccoMasso(i + 1, x_iniziale, y_iniziale, self.DENSITA, self.FORMA_BLOCCO, dimensioni, coeff_attrito_volvimento, coeff_drag_aria)
            blocco.velocita_x = [float(vx_init)]
            blocco.velocita_y = [float(vy_init)]
            blocco.velocita_angolare = [random.uniform(-1.5, 1.5)]
            blocco.stato_moto = 'Volo (Salto)'
            self.blocchi.append(blocco)

        self._inizializza_array_vettoriali()

    def _inizializza_array_vettoriali(self):
        n = len(self.blocchi)
        self.vec_x0 = np.array([b.posizioni_x[0] for b in self.blocchi], dtype=np.float64)
        self.vec_x = self.vec_x0.copy()
        self.vec_y = np.array([b.posizioni_y[0] for b in self.blocchi], dtype=np.float64)
        self.vec_vx = np.array([b.velocita_x[0] for b in self.blocchi], dtype=np.float64)
        self.vec_vy = np.array([b.velocita_y[0] for b in self.blocchi], dtype=np.float64)
        self.vec_omega = np.array([b.velocita_angolare[0] for b in self.blocchi], dtype=np.float64)
        self.vec_angolo = np.array([b.angolo[0] for b in self.blocchi], dtype=np.float64)

        self.vec_massa = np.array([b.massa for b in self.blocchi], dtype=np.float64)
        self.vec_inerzia = np.array([b.momento_inerzia for b in self.blocchi], dtype=np.float64)
        self.vec_area = np.array([b.area_frontale for b in self.blocchi], dtype=np.float64)
        self.vec_drag = np.array([b.coeff_drag_aria for b in self.blocchi], dtype=np.float64)
        self.vec_attrito = np.array([b.coeff_attrito_volvimento for b in self.blocchi], dtype=np.float64)

        if self.FORMA_BLOCCO == 'Sfera':
            self.vec_raggio = np.array([b.raggio for b in self.blocchi], dtype=np.float64)
            self.vec_dim_l = np.zeros(n, dtype=np.float64)
            self.vec_dim_h = np.zeros(n, dtype=np.float64)
            self.vec_fattore_forma = np.ones(n, dtype=np.float64)
        else:
            self.vec_raggio = np.zeros(n, dtype=np.float64)
            self.vec_dim_l = np.array([b.dimensioni[0] for b in self.blocchi], dtype=np.float64)
            self.vec_dim_h = np.array([b.dimensioni[1] for b in self.blocchi], dtype=np.float64)
            # Rapporto di snellezza/spigolosita': i blocchi prismatici dissipano molta piu' energia nel rotolamento di una sfera
            aspetti = np.maximum(self.vec_dim_l, self.vec_dim_h) / np.maximum(0.05, np.minimum(self.vec_dim_l, self.vec_dim_h))
            self.vec_fattore_forma = np.clip(1.25 + 0.35 * (aspetti - 1.0), 1.25, 2.40)

        self.vec_cooldown = np.zeros(n, dtype=np.int32)
        self.vec_stasi_orizzontale = np.zeros(n, dtype=np.int32)
        self.vec_active = np.ones(n, dtype=bool)
        self.vec_congelato = np.zeros(n, dtype=bool)
        # 0 = Volo (Salto), 2 = Rotolamento
        self.vec_stato_moto = np.zeros(n, dtype=np.int32)
        self.vec_num_salti = np.zeros(n, dtype=np.int32)
        self.vec_dist_rotolamento = np.zeros(n, dtype=np.float64)
        # Intervallo spaziale variabile tra macro-asperita'/gradini del versante (m)
        self.vec_prossimo_rilancio_m = np.random.uniform(0.8, 3.2, size=n)

    def calcola_energie(self, blocco):
        Ek_trasl = 0.5 * blocco.massa * (blocco.velocita_x[-1]**2 + blocco.velocita_y[-1]**2)
        Ek_rot = 0.5 * blocco.momento_inerzia * blocco.velocita_angolare[-1]**2
        Ek_tot = Ek_trasl + Ek_rot
        Ep = blocco.massa * self.G * (blocco.posizioni_y[-1] - self.y_riferimento_energia)
        return Ek_tot, Ep

    def _finalizza_blocchi_residui(self, motivo):
        for idx in np.where(self.vec_active)[0]:
            b = self.blocchi[idx]
            b.is_congelato = True
            b.is_active = False
            b.final_status = motivo
            b.final_time = self.tempo_corrente
            b.num_salti = int(self.vec_num_salti[idx])
            if "Arrestato" in motivo:
                self.massi_arrestati_x.append(float(self.vec_x[idx]))
        self.vec_active[:] = False
        self.vec_congelato[:] = True

    def step_simulazione(self):
        self.tempo_corrente += self.DT
        self.frame_corrente += 1

        attivi_mask = self.vec_active & (~self.vec_congelato)
        if not np.any(attivi_mask):
            self._finalizza_blocchi_residui("Arrestato (Moto orizzontale esaurito)")
            return False

        if self.tempo_corrente >= self.TEMPO_TOTALE:
            self._finalizza_blocchi_residui("Tempo massimo raggiunto")
            return False

        idx_act = np.where(attivi_mask)[0]

        x = self.vec_x[idx_act]
        y = self.vec_y[idx_act]
        vx = self.vec_vx[idx_act]
        vy = self.vec_vy[idx_act]
        omega = self.vec_omega[idx_act]
        angolo_corrente = self.vec_angolo[idx_act]
        stato_prev = self.vec_stato_moto[idx_act]
        cooldown = np.maximum(0, self.vec_cooldown[idx_act] - 1)
        dist_rot = self.vec_dist_rotolamento[idx_act]
        prossimo_rilancio = self.vec_prossimo_rilancio_m[idx_act]

        massa = self.vec_massa[idx_act]
        inerzia = self.vec_inerzia[idx_act]
        area = self.vec_area[idx_act]
        drag = self.vec_drag[idx_act]
        attrito = self.vec_attrito[idx_act]
        fattore_forma = self.vec_fattore_forma[idx_act]

        # --- 1. PREDIZIONE BALISTICA IN ARIA (Volo / Salto) ---
        Fx = np.zeros_like(x)
        Fy = -massa * self.G
        v_rel = np.hypot(vx, vy)
        drag_mask = v_rel > 1e-4
        if np.any(drag_mask):
            f_drag_coeff = -0.5 * self.DENSITA_ARIA * v_rel[drag_mask] * area[drag_mask] * drag[drag_mask]
            Fx[drag_mask] += f_drag_coeff * vx[drag_mask]
            Fy[drag_mask] += f_drag_coeff * vy[drag_mask]

        ax = Fx / massa
        ay = Fy / massa

        x_ball = x + vx * self.DT + 0.5 * ax * self.DT**2
        y_ball = y + vy * self.DT + 0.5 * ay * self.DT**2
        vx_ball = vx + ax * self.DT
        vy_ball = vy + ay * self.DT

        # --- 2. GEOMETRIA DEL PENDIO ---
        y_p0 = self.profilo_pendio_interpolator(x)
        dy0 = self.profilo_pendio_interpolator(x, 1)
        theta0 = np.arctan(dy0)
        cos0, sin0 = np.cos(theta0), np.sin(theta0)
        tan_x0, tan_y0 = cos0, sin0

        y_p1 = self.profilo_pendio_interpolator(x_ball)
        dy1 = self.profilo_pendio_interpolator(x_ball, 1)
        theta1 = np.arctan(dy1)
        cos1, sin1 = np.cos(theta1), np.sin(theta1)
        norm_x1, norm_y1 = -sin1, cos1
        tan_x1, tan_y1 = cos1, sin1

        angolo_relativo = angolo_corrente - theta1
        if self.FORMA_BLOCCO == 'Sfera':
            raggio_effettivo = self.vec_raggio[idx_act]
            fattore_spigolo = np.ones_like(raggio_effettivo)
        else:
            raggio_effettivo = (
                np.abs(self.vec_dim_l[idx_act] / 2.0 * np.sin(angolo_relativo)) +
                np.abs(self.vec_dim_h[idx_act] / 2.0 * np.cos(angolo_relativo))
            )
            r_min_p = 0.5 * np.minimum(self.vec_dim_l[idx_act], self.vec_dim_h[idx_act])
            r_max_p = 0.5 * np.hypot(self.vec_dim_l[idx_act], self.vec_dim_h[idx_act])
            eccentricita = (raggio_effettivo - r_min_p) / np.maximum(1e-4, r_max_p - r_min_p)
            fattore_spigolo = 0.85 + 0.85 * eccentricita

        dist_norm_ball = (y_ball - y_p1) * cos1

        if len(self.massi_arrestati_x) > 0:
            arr_x = np.array(self.massi_arrestati_x, dtype=np.float64)
            presenza_detrito = np.any(np.abs(x_ball[:, None] - arr_x[None, :]) < 12.0, axis=1)
        else:
            presenza_detrito = np.zeros_like(x_ball, dtype=bool)

        x_new = x_ball.copy()
        y_new = y_ball.copy()
        vx_new = vx_ball.copy()
        vy_new = vy_ball.copy()
        stato_moto = np.zeros_like(idx_act, dtype=np.int32)

        era_rotolamento = (stato_prev == 2)
        era_volo = ~era_rotolamento

        # =====================================================================
        # RAMO A: BLOCCHI IN ROTOLAMENTO (stato_prev == 2)
        # =====================================================================
        if np.any(era_rotolamento):
            r_idx = np.where(era_rotolamento)[0]

            vt_curr = vx[r_idx] * tan_x0[r_idx] + vy[r_idx] * tan_y0[r_idx]
            g_n = np.maximum(0.0, self.G * cos0[r_idx])
            g_t_valle = -self.G * sin0[r_idx]

            rn_loc = self.coeff_restituzione_normale_interpolator(x[r_idx])
            rt_loc = self.coeff_restituzione_tangenziale_interpolator(x[r_idx])

            # 1) Dissipazione realistica al rotolamento (no comportamento da "biglia"):
            #    - Dipende dalla forma (prisma impunta sugli spigoli -> fattore_forma > 1)
            #    - Aumenta su suoli deformabili/vegetati (basso rn_loc) e su accumuli detritici
            #    - Aumenta a bassa velocita' per effetto d'incastro tra blocchi/asperita'
            rugosita_suolo = np.clip(1.0 - rn_loc, 0.02, 0.45)
            fattore_forma_rot = 1.0 + 0.10 * (fattore_forma[r_idx] - 1.0)
            mu_base = attrito[r_idx] * 0.62 * fattore_forma_rot * (1.0 + 0.15 * rugosita_suolo)
            mu_detrito = np.where(presenza_detrito[r_idx], 1.05, 1.0)
            freno_incaglio = np.where(np.abs(vt_curr) < 0.22, 1.0 + 0.15 * (1.0 - np.abs(vt_curr) / 0.22), 1.0)
            mu_r_eff = mu_base * mu_detrito * freno_incaglio

            smorzamento_spigoli = 0.005 * fattore_forma_rot * rugosita_suolo * np.abs(vt_curr)

            f_drag_t = 0.5 * self.DENSITA_ARIA * (vt_curr**2) * area[r_idx] * drag[r_idx] / np.maximum(1.0, massa[r_idx])
            forza_frenante = np.where(
                np.abs(vt_curr) > 1e-4,
                np.sign(vt_curr) * (mu_r_eff * g_n + f_drag_t + smorzamento_spigoli),
                0.0
            )

            factor_I = 1.0 / (1.0 + inerzia[r_idx] / np.maximum(1e-6, massa[r_idx] * raggio_effettivo[r_idx]**2))
            a_tang = (g_t_valle - forza_frenante) * factor_I
            vt_next = vt_curr + a_tang * self.DT

            # Se la velocita' cambia segno o scende sotto soglia con pendenza insufficiente -> arresto sul versante
            inversione_moto = (vt_curr * vt_next) < 0.0
            fermo_sul_pendio = inversione_moto | (
                (np.abs(vt_next) < 0.08) & (np.abs(g_t_valle) <= mu_r_eff * g_n)
            )
            vt_next = np.where(fermo_sul_pendio, 0.0, vt_next)

            ds = vt_next * self.DT
            dist_rot[r_idx] += np.abs(ds)

            x_rot = x[r_idx] + ds * tan_x0[r_idx]
            y_p_rot = self.profilo_pendio_interpolator(x_rot)
            dy_rot = self.profilo_pendio_interpolator(x_rot, 1)
            d2y_rot = self.profilo_pendio_interpolator(x_rot, 2)
            theta_rot = np.arctan(dy_rot)
            cos_rot, sin_rot = np.cos(theta_rot), np.sin(theta_rot)
            norm_x_rot, norm_y_rot = -sin_rot, cos_rot
            tan_x_rot, tan_y_rot = cos_rot, sin_rot

            y_rot = y_p_rot + raggio_effettivo[r_idx] / np.maximum(0.25, cos_rot)
            vx_rot = vt_next * tan_x_rot
            vy_rot = vt_next * tan_y_rot

            # 2) Ritorno in saltazione (uscita dal rotolamento):
            #    a) Distacco balistico su convessita' / cambio pendenza (indipendente dal verso di discesa)
            curvatura_signed = d2y_rot / np.maximum(0.125, (1.0 + dy_rot**2)**1.5)
            # Verso valle: se la pendenza aumenta verso valle, la curva e' convessa verso l'alto
            convessita_valle = (curvatura_signed * np.sign(vt_next)) < -0.0015
            a_centripeta = (vt_next**2) * np.abs(curvatura_signed)
            stacco_dosso = convessita_valle & (a_centripeta > 0.55 * self.G * np.maximum(0.0, cos_rot)) & (np.abs(vt_next) > 1.6)

            #    b) Cambio brusco di inclinazione verso pendenza maggiore (gradino/rottura di pendio)
            aumento_pendenza_valle = np.maximum(0.0, np.abs(theta_rot) - np.abs(theta0[r_idx]))
            v_lancio_rottura = np.abs(vt_next) * np.sin(aumento_pendenza_valle)
            stacco_rottura = (v_lancio_rottura > 0.12) & (np.abs(vt_next) > 0.90) & (cooldown[r_idx] == 0)

            #    c) Urto contro spigolo / macro-asperita' su tratti (> 13.5 gradi)
            pendenza_deg_rot = np.rad2deg(np.abs(theta_rot))
            incontro_asperita = (
                (dist_rot[r_idx] >= prossimo_rilancio[r_idx]) &
                (np.abs(vt_next) > 0.95) &
                (pendenza_deg_rot > 13.5) &
                (cooldown[r_idx] == 0) &
                (rn_loc >= 0.08)
            )

            torna_in_volo = stacco_dosso | stacco_rottura | incontro_asperita

            stay_rot = ~torna_in_volo
            if np.any(stay_rot):
                sr = r_idx[stay_rot]
                stato_moto[sr] = 2
                x_new[sr] = x_rot[stay_rot]
                y_new[sr] = y_rot[stay_rot]
                vx_new[sr] = vx_rot[stay_rot]
                vy_new[sr] = vy_rot[stay_rot]
                omega[sr] = -vt_next[stay_rot] / np.maximum(1e-4, raggio_effettivo[sr])

            if np.any(torna_in_volo):
                tv = r_idx[torna_in_volo]
                tv_loc = np.where(torna_in_volo)[0]

                # Componente normale verso l'alto generata dal trampolino/spigolo
                impulso_asperita = (
                    (0.18 + 0.24 * rn_loc[tv_loc]) *
                    np.abs(vt_next[tv_loc]) *
                    fattore_spigolo[tv] *
                    np.random.uniform(0.80, 1.35, size=len(tv_loc))
                )
                v_n_decollo = np.maximum(1.35, np.maximum(v_lancio_rottura[tv_loc], impulso_asperita))
                # Nel trampolino parte dell'energia tangenziale si converte in normale senza perdita eccessiva su detrito/bosco
                fattore_rid_vt = np.clip(0.90 * rt_loc[tv_loc], 0.62, 0.94)
                v_t_decollo = fattore_rid_vt * vt_next[tv_loc]

                stato_moto[tv] = 0
                cooldown[tv] = 6
                dist_rot[tv] = 0.0
                prossimo_rilancio[tv] = np.random.uniform(0.8, 3.2, size=len(tv))
                self.vec_num_salti[idx_act[tv]] += 1

                x_new[tv] = x_rot[tv_loc] + 0.09 * norm_x_rot[tv_loc]
                y_new[tv] = y_rot[tv_loc] + 0.09 * norm_y_rot[tv_loc]
                vx_new[tv] = v_t_decollo * tan_x_rot[tv_loc] + v_n_decollo * norm_x_rot[tv_loc]
                vy_new[tv] = v_t_decollo * tan_y_rot[tv_loc] + v_n_decollo * norm_y_rot[tv_loc]
                omega[tv] = -v_t_decollo / np.maximum(1e-4, raggio_effettivo[tv])

        # =====================================================================
        # RAMO B: BLOCCHI IN VOLO / SALTO (stato_prev == 0)
        # =====================================================================
        if np.any(era_volo):
            v_idx = np.where(era_volo)[0]
            contatto_volo = dist_norm_ball[v_idx] <= (raggio_effettivo[v_idx] + 0.015)

            if np.any(contatto_volo):
                c_loc = np.where(contatto_volo)[0]
                c_idx = v_idx[c_loc]

                v_dot_n = vx_ball[c_idx] * norm_x1[c_idx] + vy_ball[c_idx] * norm_y1[c_idx]
                v_dot_t = vx_ball[c_idx] * tan_x1[c_idx] + vy_ball[c_idx] * tan_y1[c_idx]

                rn = self.coeff_restituzione_normale_interpolator(x_ball[c_idx])
                rt = self.coeff_restituzione_tangenziale_interpolator(x_ball[c_idx])

                # Dispersione stocastica +/-25% sulla restituzione normale per orientazione spigolo/rugosita'
                rn_eff = np.clip(rn * np.random.uniform(0.75, 1.25, size=len(c_idx)), 0.06, 0.88)
                v_n_post = -rn_eff * np.minimum(0.0, v_dot_n)
                # Su terreno detritico/vegetato anche la componente tangenziale subisce maggior smorzamento
                rt_eff = np.clip(rt * np.where(presenza_detrito[c_idx], 0.85, 1.0), 0.15, 0.95)
                v_t_post = rt_eff * v_dot_t

                rimbalza = (v_n_post >= 0.55) & (cooldown[c_idx] == 0)
                atterra_rotola = ~rimbalza

                if np.any(rimbalza):
                    rb_sub = np.where(rimbalza)[0]
                    rb_idx = c_idx[rb_sub]

                    stato_moto[rb_idx] = 0
                    cooldown[rb_idx] = 4
                    self.vec_num_salti[idx_act[rb_idx]] += 1

                    vx_new[rb_idx] = v_n_post[rb_sub] * norm_x1[rb_idx] + v_t_post[rb_sub] * tan_x1[rb_idx]
                    vy_new[rb_idx] = v_n_post[rb_sub] * norm_y1[rb_idx] + v_t_post[rb_sub] * tan_y1[rb_idx]

                    delta_vt = (1.0 - rt_eff[rb_sub]) * v_dot_t[rb_sub]
                    omega[rb_idx] += (massa[rb_idx] * raggio_effettivo[rb_idx] * delta_vt) / np.maximum(1e-6, inerzia[rb_idx])

                    err_n = (raggio_effettivo[rb_idx] - dist_norm_ball[rb_idx]) + 0.03
                    x_new[rb_idx] = x_ball[rb_idx] + err_n * norm_x1[rb_idx]
                    y_new[rb_idx] = y_ball[rb_idx] + err_n * norm_y1[rb_idx]

                if np.any(atterra_rotola):
                    ar_sub = np.where(atterra_rotola)[0]
                    ar_idx = c_idx[ar_sub]

                    stato_moto[ar_idx] = 2
                    dist_rot[ar_idx] = 0.0
                    prossimo_rilancio[ar_idx] = np.random.uniform(0.8, 3.2, size=len(ar_idx))
                    # Perdita di energia all'impatto di transizione volo->rotolamento
                    v_t_trans = 0.96 * v_t_post[ar_sub]
                    vx_new[ar_idx] = v_t_trans * tan_x1[ar_idx]
                    vy_new[ar_idx] = v_t_trans * tan_y1[ar_idx]
                    omega[ar_idx] = -v_t_trans / np.maximum(1e-4, raggio_effettivo[ar_idx])

                    err_n = raggio_effettivo[ar_idx] - dist_norm_ball[ar_idx]
                    x_new[ar_idx] = x_ball[ar_idx] + err_n * norm_x1[ar_idx]
                    y_new[ar_idx] = y_ball[ar_idx] + err_n * norm_y1[ar_idx]

        angolo_new = angolo_corrente + omega * self.DT
        dx_step = np.abs(x_new - x)
        vx_abs = np.abs(vx_new)

        self.vec_x[idx_act] = x_new
        self.vec_y[idx_act] = y_new
        self.vec_vx[idx_act] = vx_new
        self.vec_vy[idx_act] = vy_new
        self.vec_omega[idx_act] = omega
        self.vec_angolo[idx_act] = angolo_new
        self.vec_cooldown[idx_act] = cooldown
        self.vec_stato_moto[idx_act] = stato_moto
        self.vec_dist_rotolamento[idx_act] = dist_rot
        self.vec_prossimo_rilancio_m[idx_act] = prossimo_rilancio

        # --- 4. ARRESTO SUL PENDIO O AL PIEDE ---
        y_pendio_curr = self.profilo_pendio_interpolator(x_new)
        dy_dx_curr = self.profilo_pendio_interpolator(x_new, 1)
        pendenza_gradi_abs = np.rad2deg(np.abs(np.arctan(dy_dx_curr)))
        distanza_orizzontale_totale = np.abs(x_new - self.vec_x0[idx_act])

        # Arresto ammesso ovunque lungo il versante quando il blocco e' in rotolamento e la velocita' e' esaurita
        # (su pendii < 34 gradi dove l'attrito supera la componente gravitativa)
        moto_esaurito = (
            (stato_moto == 2) &
            (distanza_orizzontale_totale > 6.0) &
            (vx_abs < 0.03) &
            (dx_step < 0.0004) &
            (pendenza_gradi_abs < 23.5)
        )

        stasi_curr = self.vec_stasi_orizzontale[idx_act]
        stasi_curr = np.where(moto_esaurito, stasi_curr + 1, 0)
        self.vec_stasi_orizzontale[idx_act] = stasi_curr

        soglia_step_arresto = max(60, int(round(0.60 / max(1e-6, self.DT))))
        cond_arresto = stasi_curr >= soglia_step_arresto

        cond_fuori = (
            (y_new < y_pendio_curr - SOGLIA_PROFONDITA_FUORI_PENDIO_Y) |
            (x_new > self.x_pendio_max_csv + 50.0) |
            (x_new < self.x_pendio_min_csv - 50.0)
        )

        stato_str_map = {0: 'Volo (Salto)', 2: 'Rotolamento'}
        salva_traccia_frame = (self.frame_corrente % 5 == 0)

        for k, global_idx in enumerate(idx_act):
            b = self.blocchi[global_idx]
            b.stato_moto = stato_str_map[int(stato_moto[k])]
            b.counter_stasi_orizzontale = int(stasi_curr[k])
            b.num_salti = int(self.vec_num_salti[global_idx])

            if salva_traccia_frame or cond_arresto[k] or cond_fuori[k]:
                b.posizioni_x.append(float(x_new[k]))
                b.posizioni_y.append(float(y_new[k]))
                b.velocita_x.append(float(vx_new[k]))
                b.velocita_y.append(float(vy_new[k]))
                b.velocita_angolare.append(float(omega[k]))
                b.angolo.append(float(angolo_new[k]))

            if cond_arresto[k]:
                self.vec_vx[global_idx] = 0.0
                self.vec_vy[global_idx] = 0.0
                self.vec_omega[global_idx] = 0.0
                self.vec_congelato[global_idx] = True
                self.vec_active[global_idx] = False
                b.is_congelato = True
                b.is_active = False
                b.final_status = "Arrestato (Fine moto sul versante)"
                b.final_time = self.tempo_corrente
                self.massi_arrestati_x.append(float(x_new[k]))
            elif cond_fuori[k]:
                self.vec_active[global_idx] = False
                b.is_active = False
                b.final_status = "Fuori dal pendio"
                b.final_time = self.tempo_corrente

            if self.tempo_corrente - b.last_saved_time >= self.PASSO_SALVATAGGIO_OUTPUT or not b.is_active:
                Ek_tot, Ep = self.calcola_energie(b)
                b.output_data.append({
                    'Tempo (s)': self.tempo_corrente,
                    'Pos_X (m)': float(x_new[k]),
                    'Pos_Y (m)': float(y_new[k]),
                    'Vel_X (m/s)': float(vx_new[k]),
                    'Vel_Y (m/s)': float(vy_new[k]),
                    'Vel_Ang (rad/s)': float(omega[k]),
                    'Ek_Tot (J)': Ek_tot,
                    'Ep (J)': Ep,
                    'E_Tot (J)': Ek_tot + Ep,
                    'Stato Moto': b.stato_moto,
                    'Num Salti': b.num_salti,
                    'Stato Finale': b.final_status
                })
                b.last_saved_time = self.tempo_corrente

        if not np.any(self.vec_active & (~self.vec_congelato)):
            self._finalizza_blocchi_residui("Arrestato (Fine moto sul versante)")
            return False

        return True

    def esporta_log_debug_automatico(self):
        if not self.timestamp_avvio:
            self.timestamp_avvio = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"debug_simulazione_{self.timestamp_avvio}.log"
        try:
            x_fin = [b.posizioni_x[-1] for b in self.blocchi if b.posizioni_x]
            y_fin = [b.posizioni_y[-1] for b in self.blocchi if b.posizioni_y]
            stati = pd.Series([b.final_status for b in self.blocchi]).value_counts().to_dict()
            with open(filename, "w", encoding="utf-8") as f:
                f.write("=== LOG DEBUG AUTOMATICO CADUTA MASSI (v65_rev4) ===\n")
                f.write(f"Timestamp Avvio: {self.timestamp_avvio}\n")
                f.write(f"Tempo Totale Raggiunto: {self.tempo_corrente:.3f} s\n")
                f.write(f"Numero Totale Blocchi: {len(self.blocchi)}\n")
                f.write(f"Stati Finali: {stati}\n")
                if x_fin:
                    f.write(f"X Finale (min / med / max): {np.min(x_fin):.2f} / {np.median(x_fin):.2f} / {np.max(x_fin):.2f} m\n")
                if y_fin:
                    f.write(f"Y Finale (min / med / max): {np.min(y_fin):.2f} / {np.median(y_fin):.2f} / {np.max(y_fin):.2f} m\n")
                for b in self.blocchi[:10]:
                    f.write(
                        f"Masso {b.id:02d}: X0={b.posizioni_x[0]:.2f} -> Xf={b.posizioni_x[-1]:.2f} m | "
                        f"Y0={b.posizioni_y[0]:.2f} -> Yf={b.posizioni_y[-1]:.2f} m | "
                        f"Salti={b.num_salti} | Stato={b.final_status}\n"
                    )
            return filename
        except Exception:
            return None

    def salva_output_csv(self, filename):
        all_blocks_data = []
        for blocco in self.blocchi:
            df_block = pd.DataFrame(blocco.output_data)
            df_block['ID_Masso'] = blocco.id
            df_block['Forma'] = blocco.forma
            df_block['Massa (kg)'] = blocco.massa
            all_blocks_data.append(df_block)
        if not all_blocks_data:
            return False
        try:
            pd.concat(all_blocks_data, ignore_index=True).to_csv(filename, index=False)
            return True
        except Exception:
            return False


class SimulazioneWorker(QThread):
    aggiornamento_grafica = pyqtSignal()
    progresso_aggiornato = pyqtSignal(int, str)
    simulazione_terminata = pyqtSignal(bool)

    def __init__(self, simulatore):
        super().__init__()
        self.simulatore = simulatore
        self._is_running = True
        self.timer = QElapsedTimer()

    def run(self):
        self.timer.start()
        last_emit_time = 0
        total_count = max(1, len(self.simulatore.blocchi))
        disegna_live = (total_count <= 50)

        while self._is_running:
            for _ in range(25):
                continua = self.simulatore.step_simulazione()
                if not continua or not self._is_running:
                    break

            current_time = self.timer.elapsed()
            if current_time - last_emit_time >= 80 or not continua:
                if disegna_live or not continua:
                    self.aggiornamento_grafica.emit()

                active_count = int(np.sum(self.simulatore.vec_active & (~self.simulatore.vec_congelato)))
                arrestati_count = total_count - active_count

                perc_tempo = (self.simulatore.tempo_corrente / max(1e-6, self.simulatore.TEMPO_TOTALE)) * 100
                perc_blocchi = (arrestati_count / total_count) * 100
                percentuale = 100 if not continua else int(max(perc_tempo, perc_blocchi))

                x_max_parz = float(np.max(self.simulatore.vec_x)) if total_count > 0 else 0.0
                elapsed_sec = current_time / 1000.0

                status_msg = (
                    f"Tempo simulato: {self.simulatore.tempo_corrente:.1f} / {self.simulatore.TEMPO_TOTALE:.0f} s (Calcolo: {elapsed_sec:.1f}s)\n"
                    f"Blocchi fermi / completati: {arrestati_count} / {total_count} ({perc_blocchi:.0f}%)\n"
                    f"Runout massimo raggiunto finora: {x_max_parz:.1f} m"
                )
                if not disegna_live and continua:
                    status_msg += "\n(Grafica live disattivata per batch > 50 massi: aggiornamento a fine calcolo)"

                print(
                    f"\r[Batch v65] t={self.simulatore.tempo_corrente:5.1f}s | "
                    f"Completati: {arrestati_count:4d}/{total_count:4d} | "
                    f"Max X: {x_max_parz:6.1f}m | CPU: {elapsed_sec:4.1f}s",
                    end="",
                    flush=True
                )

                self.progresso_aggiornato.emit(min(100, percentuale), status_msg)
                last_emit_time = current_time

            if not continua or not self._is_running:
                break

            self.msleep(10)

        print("")
        self.simulazione_terminata.emit(self._is_running)

    def stop(self):
        self._is_running = False
        self.quit()
        self.wait(1000)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Simulatore Caduta Massi v65 (Salti Multipli, Rilancio da Rotolamento e Arresto su Versante)")
        self.setGeometry(100, 100, 1400, 850)

        self.simulatore = SimulatoreCadutaMassi(parent_gui=self)
        self.worker = None
        self.progress_dialog = None

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        self.main_layout = QHBoxLayout(self.central_widget)
        self.splitter = QSplitter(Qt.Horizontal)
        self.main_layout.addWidget(self.splitter)

        self.create_control_panel()
        self.create_simulation_plot()

        self.splitter.addWidget(self.control_panel)
        self.splitter.addWidget(self.canvas)
        self.splitter.setSizes([450, 950])

        self.simulatore.initialize_simulation_state()
        self.draw_initial_state()
        self.update_input_fields()
        self.on_forma_blocco_changed(self.forma_blocco_combo.currentText())
        self.aggiorna_etichetta_stima()

    def create_control_panel(self):
        self.control_panel = QScrollArea()
        self.control_panel.setWidgetResizable(True)
        self.control_panel.setMinimumWidth(380)
        self.control_panel.setMaximumWidth(700)

        self.control_content_widget = QWidget()
        self.control_panel.setWidget(self.control_content_widget)
        self.control_layout = QVBoxLayout(self.control_content_widget)

        self.control_layout.addWidget(QLabel("<h2>Parametri di Simulazione v65</h2>"))
        self.form_layout = QFormLayout()
        self.input_fields = {}

        self.add_input_field("gravita", "Gravità (m/s²):", str(G_DEFAULT), QDoubleValidator())
        self.add_input_field("passo_temporale", "Passo Temporale (s):", str(DT_DEFAULT), QDoubleValidator())
        self.add_input_field("tempo_totale", "Tempo Totale Max (s):", str(TEMPO_TOTALE_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("passo_salvataggio_output", "Passo Salv. Output (s):", str(PASSO_SALVATAGGIO_OUTPUT_DEFAULT), QDoubleValidator())
        self.add_input_field("num_massi", "Numero Massi (Monte Carlo):", str(NUM_MASSI_DEFAULT), QIntValidator())
        self.add_input_field("densita", "Densità Masso (kg/m³):", str(DENSITA_DEFAULT), QDoubleValidator())

        self.form_layout.addRow(QLabel("<b>Forma Blocco:</b>"), self.create_forma_blocco_selector())

        self.add_input_field("volume_min", "Volume Min (m³):", str(VOLUME_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("volume_max", "Volume Max (m³):", str(VOLUME_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("larghezza_min", "Larghezza Min (m):", str(LARGHEZZA_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("larghezza_max", "Larghezza Max (m):", str(LARGHEZZA_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("altezza_min", "Altezza Min (m):", str(ALTEZZA_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("altezza_max", "Altezza Max (m):", str(ALTEZZA_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("profondita_min", "Profondità Min (m):", str(PROFONDITA_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("profondita_max", "Profondità Max (m):", str(PROFONDITA_MAX_DEFAULT), QDoubleValidator())

        self.add_input_field("attrito_volvimento_min", "Attrito Volvimento Min:", str(COEFF_ATTRITO_VOLVIMENTO_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("attrito_volvimento_max", "Attrito Volvimento Max:", str(COEFF_ATTRITO_VOLVIMENTO_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("drag_aria_min", "Drag Aria Min:", str(COEFF_DRAG_ARIA_MIN_DEFAULT), QDoubleValidator())
        self.add_input_field("drag_aria_max", "Drag Aria Max:", str(COEFF_DRAG_ARIA_MAX_DEFAULT), QDoubleValidator())
        self.add_input_field("densita_aria", "Densità Aria (kg/m³):", str(DENSITA_ARIA_DEFAULT), QDoubleValidator())

        self.add_input_field("pendenza_gradi", "Pendenza Pendio (°):", str(PENDENZA_GRADI_DEFAULT), QDoubleValidator())
        self.add_input_field("pos_x_iniziale", "Pos. X Iniziale (m):", str(X0_DEFAULT), QDoubleValidator())
        self.add_input_field("offset_y_iniziale", "Offset Y Iniziale (m):", str(Y_INIZIALE_OFFSET_DEFAULT), QDoubleValidator())
        self.add_input_field("coeff_restituzione_normale", "Coeff. Rest. Normale:", str(COEFF_RESTITUZIONE_NORMALE_DEFAULT), QDoubleValidator())
        self.add_input_field("coeff_restituzione_tangenziale", "Coeff. Rest. Tangenziale:", str(COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT), QDoubleValidator())

        self.control_layout.addLayout(self.form_layout)

        self.stima_label = QLabel("Durata stimata calcolo: calcolo...")
        self.stima_label.setStyleSheet(
            "background-color: #EBF5FB; color: #1B4F72; padding: 8px; "
            "border: 1px solid #AED6F1; border-radius: 4px; font-weight: bold;"
        )
        self.control_layout.addWidget(self.stima_label)

        for key in ['num_massi', 'passo_temporale', 'tempo_totale', 'pendenza_gradi']:
            self.input_fields[key].textChanged.connect(self.aggiorna_etichetta_stima_da_gui)

        self.button_layout = QHBoxLayout()
        self.apply_params_button = QPushButton("Applica Parametri")
        self.apply_params_button.clicked.connect(self.apply_parameters_and_reset_view)
        self.button_layout.addWidget(self.apply_params_button)

        self.start_button = QPushButton("Avvia Simulazione")
        self.start_button.clicked.connect(self.start_simulation)
        self.button_layout.addWidget(self.start_button)

        self.stop_button = QPushButton("Ferma Simulazione")
        self.stop_button.clicked.connect(self.stop_simulation)
        self.stop_button.setEnabled(False)
        self.button_layout.addWidget(self.stop_button)

        self.reset_button = QPushButton("Reset Simulazione")
        self.reset_button.clicked.connect(self.reset_simulation)
        self.button_layout.addWidget(self.reset_button)
        self.control_layout.addLayout(self.button_layout)

        self.file_button_layout = QHBoxLayout()
        self.load_csv_button = QPushButton("Carica Pendio da CSV")
        self.load_csv_button.clicked.connect(self.load_pendio_csv)
        self.file_button_layout.addWidget(self.load_csv_button)

        self.csv_status_label = QLabel("Nessun CSV (Usa valori GUI)")
        self.csv_status_label.setStyleSheet("color: #7F8C8D; font-style: italic;")
        self.file_button_layout.addWidget(self.csv_status_label)

        self.save_output_button = QPushButton("Salva Dati Output CSV")
        self.save_output_button.clicked.connect(self.save_output_csv_file)
        self.file_button_layout.addWidget(self.save_output_button)
        self.control_layout.addLayout(self.file_button_layout)

        self.report_button = QPushButton("Mostra Report Statistico NTC")
        self.report_button.clicked.connect(self.show_final_results_summary)
        self.control_layout.addWidget(self.report_button)

        self.control_layout.addStretch()

    def aggiorna_etichetta_stima_da_gui(self):
        try:
            n_val = int(self.input_fields['num_massi'].text())
            dt_val = float(self.input_fields['passo_temporale'].text())
            tmax_val = float(self.input_fields['tempo_totale'].text())
            if n_val > 0 and dt_val > 0 and tmax_val > 0:
                self.simulatore.NUM_MASSI = n_val
                self.simulatore.DT = dt_val
                self.simulatore.TEMPO_TOTALE = tmax_val
                if not self.simulatore.is_csv_loaded and self.input_fields['pendenza_gradi'].text():
                    self.simulatore.PENDENZA_GRADI = float(self.input_fields['pendenza_gradi'].text())
                    self.simulatore.PENDENZA_RAD = np.deg2rad(self.simulatore.PENDENZA_GRADI)
                    self.simulatore._crea_profilo_pendio_default()
                self.aggiorna_etichetta_stima()
        except ValueError:
            pass

    def aggiorna_etichetta_stima(self):
        sec, ops = self.simulatore.stima_durata_calcolo()
        if sec < 60:
            tempo_str = f"~{max(0.2, sec):.1f} secondi"
        else:
            minuti = int(sec // 60)
            secondi_res = int(sec % 60)
            tempo_str = f"~{minuti} min {secondi_res} s"
        modalita = "Live + Batch" if self.simulatore.NUM_MASSI <= 50 else "Batch veloce (grafica a fine corsa)"
        self.stima_label.setText(f"Stima calcolo ({self.simulatore.NUM_MASSI} massi): {tempo_str}\nModalità: {modalita}")

    def add_input_field(self, name, label_text, default_value, validator=None):
        line_edit = QLineEdit(default_value)
        if validator:
            line_edit.setValidator(validator)
        self.form_layout.addRow(QLabel(label_text), line_edit)
        self.input_fields[name] = line_edit

    def create_forma_blocco_selector(self):
        self.forma_blocco_combo = QComboBox()
        self.forma_blocco_combo.addItems(['Sfera', 'Prisma'])
        self.forma_blocco_combo.setCurrentText(FORMA_BLOCCO_DEFAULT)
        self.forma_blocco_combo.currentTextChanged.connect(self.on_forma_blocco_changed)
        return self.forma_blocco_combo

    def on_forma_blocco_changed(self, forma):
        is_prisma = (forma == 'Prisma')
        campos_prisma = ['larghezza_min', 'larghezza_max', 'altezza_min', 'altezza_max', 'profondita_min', 'profondita_max']
        for name in campos_prisma:
            widget = self.input_fields[name]
            widget.setEnabled(is_prisma)
            if not is_prisma:
                widget.clear()
            else:
                if name == 'larghezza_min':
                    widget.setText(str(self.simulatore.LARGHEZZA_MIN))
                elif name == 'larghezza_max':
                    widget.setText(str(self.simulatore.LARGHEZZA_MAX))
                elif name == 'altezza_min':
                    widget.setText(str(self.simulatore.ALTEZZA_MIN))
                elif name == 'altezza_max':
                    widget.setText(str(self.simulatore.ALTEZZA_MAX))
                elif name == 'profondita_min':
                    widget.setText(str(self.simulatore.PROFONDITA_MIN))
                elif name == 'profondita_max':
                    widget.setText(str(self.simulatore.PROFONDITA_MAX))

        self.input_fields['volume_min'].setEnabled(True)
        self.input_fields['volume_max'].setEnabled(True)
        if not self.input_fields['volume_min'].text():
            self.input_fields['volume_min'].setText(str(self.simulatore.VOLUME_MIN))
            self.input_fields['volume_max'].setText(str(self.simulatore.VOLUME_MAX))

    def update_csv_gui_status(self):
        is_csv = self.simulatore.is_csv_loaded
        campos_pendio_gui = ['pendenza_gradi', 'coeff_restituzione_normale', 'coeff_restituzione_tangenziale']
        for name in campos_pendio_gui:
            widget = self.input_fields[name]
            widget.setEnabled(not is_csv)
            if is_csv:
                widget.clear()
            else:
                if name == 'pendenza_gradi':
                    widget.setText(str(self.simulatore.PENDENZA_GRADI))
                elif name == 'coeff_restituzione_normale':
                    widget.setText(str(self.simulatore.COEFF_RESTITUZIONE_NORMALE_DEFAULT_FALLBACK))
                elif name == 'coeff_restituzione_tangenziale':
                    widget.setText(str(self.simulatore.COEFF_RESTITUZIONE_TANGENZIALE_DEFAULT_FALLBACK))

    def update_input_fields(self):
        self.input_fields['gravita'].setText(str(self.simulatore.G))
        self.input_fields['passo_temporale'].setText(str(self.simulatore.DT))
        self.input_fields['tempo_totale'].setText(str(self.simulatore.TEMPO_TOTALE))
        self.input_fields['passo_salvataggio_output'].setText(str(self.simulatore.PASSO_SALVATAGGIO_OUTPUT))
        self.input_fields['num_massi'].setText(str(self.simulatore.NUM_MASSI))
        self.input_fields['densita'].setText(str(self.simulatore.DENSITA))
        self.forma_blocco_combo.setCurrentText(self.simulatore.FORMA_BLOCCO)

        self.input_fields['attrito_volvimento_min'].setText(str(self.simulatore.COEFF_ATTRITO_VOLVIMENTO_MIN))
        self.input_fields['attrito_volvimento_max'].setText(str(self.simulatore.COEFF_ATTRITO_VOLVIMENTO_MAX))
        self.input_fields['drag_aria_min'].setText(str(self.simulatore.COEFF_DRAG_ARIA_MIN))
        self.input_fields['drag_aria_max'].setText(str(self.simulatore.COEFF_DRAG_ARIA_MAX))
        self.input_fields['densita_aria'].setText(str(self.simulatore.DENSITA_ARIA))
        self.input_fields['pos_x_iniziale'].setText(str(self.simulatore.x0_sim))
        self.input_fields['offset_y_iniziale'].setText(str(self.simulatore.y_offset_sim))

        self.on_forma_blocco_changed(self.simulatore.FORMA_BLOCCO)
        self.update_csv_gui_status()
        self.aggiorna_etichetta_stima()

    def apply_parameters_and_reset_view(self):
        try:
            params = {
                'gravita': self.input_fields['gravita'].text(),
                'passo_temporale': self.input_fields['passo_temporale'].text(),
                'tempo_totale': self.input_fields['tempo_totale'].text(),
                'passo_salvataggio_output': self.input_fields['passo_salvataggio_output'].text(),
                'num_massi': self.input_fields['num_massi'].text(),
                'densita': self.input_fields['densita'].text(),
                'forma_blocco': self.forma_blocco_combo.currentText(),
                'volume_min': self.input_fields['volume_min'].text(),
                'volume_max': self.input_fields['volume_max'].text(),
                'larghezza_min': self.input_fields['larghezza_min'].text(),
                'larghezza_max': self.input_fields['larghezza_max'].text(),
                'altezza_min': self.input_fields['altezza_min'].text(),
                'altezza_max': self.input_fields['altezza_max'].text(),
                'profondita_min': self.input_fields['profondita_min'].text(),
                'profondita_max': self.input_fields['profondita_max'].text(),
                'attrito_volvimento_min': self.input_fields['attrito_volvimento_min'].text(),
                'attrito_volvimento_max': self.input_fields['attrito_volvimento_max'].text(),
                'drag_aria_min': self.input_fields['drag_aria_min'].text(),
                'drag_aria_max': self.input_fields['drag_aria_max'].text(),
                'densita_aria': self.input_fields['densita_aria'].text(),
                'pendenza_gradi': self.input_fields['pendenza_gradi'].text(),
                'pos_x_iniziale': self.input_fields['pos_x_iniziale'].text(),
                'offset_y_iniziale': self.input_fields['offset_y_iniziale'].text(),
                'coeff_restituzione_normale': self.input_fields['coeff_restituzione_normale'].text(),
                'coeff_restituzione_tangenziale': self.input_fields['coeff_restituzione_tangenziale'].text()
            }
            self.simulatore.set_parameters_from_dict(params)
            self.simulatore.initialize_simulation_state()
            self.aggiorna_etichetta_stima()
            self.draw_initial_state()
        except Exception as e:
            QMessageBox.critical(self, "Errore Parametri", f"Controlla i valori inseriti: {e}")

    def create_simulation_plot(self):
        self.figure, self.ax = plt.subplots(figsize=(10, 8))
        self.canvas = FigureCanvas(self.figure)
        self.ax.set_xlabel("Posizione X (m)")
        self.ax.set_ylabel("Posizione Y (m)")
        self.ax.set_title("Simulatore Caduta Massi v65 (Salti Multipli, Rilancio da Rotolamento e Arresto su Versante)")
        self.ax.set_aspect('equal', adjustable='box')
        self.ax.grid(True)
        self.massi_grafici = []
        self.tracce_grafiche = []

    def draw_initial_state(self):
        self.ax.clear()
        self.ax.set_xlabel("Posizione X (m)")
        self.ax.set_ylabel("Posizione Y (m)")
        self.ax.set_title("Simulatore Caduta Massi v65 (Salti Multipli, Rilancio da Rotolamento e Arresto su Versante)")
        self.ax.set_aspect('equal', adjustable='box')
        self.ax.grid(True)

        if self.simulatore.x_pendio_data is not None:
            x_dense = np.linspace(np.min(self.simulatore.x_pendio_data), np.max(self.simulatore.x_pendio_data), 500)
            y_dense = self.simulatore.profilo_pendio_interpolator(x_dense)
            self.ax.plot(x_dense, y_dense, 'k-', linewidth=2, label="Pendio (CubicSpline)")

            x_min, x_max = np.min(self.simulatore.x_pendio_data), np.max(self.simulatore.x_pendio_data)
            y_min, y_max = np.min(self.simulatore.y_pendio_data), np.max(self.simulatore.y_pendio_data)
            self.ax.set_xlim(x_min - 5.0, x_max + 25.0)
            self.ax.set_ylim(y_min - 15.0, y_max + 20.0)

        self.massi_grafici = []
        self.tracce_grafiche = []
        max_display = min(50, len(self.simulatore.blocchi))
        for i in range(max_display):
            blocco = self.simulatore.blocchi[i]
            marker_size = max(3, blocco.dist_centro_vertice * 8)
            masso_g, = self.ax.plot([blocco.posizioni_x[0]], [blocco.posizioni_y[0]], 'o', markersize=marker_size, color=blocco.colore)
            traccia_g, = self.ax.plot([], [], '--', color=blocco.colore, linewidth=1.0, alpha=0.6)
            self.massi_grafici.append(masso_g)
            self.tracce_grafiche.append(traccia_g)
        self.canvas.draw()

    def update_progress_dialog(self, val, text):
        if self.progress_dialog is not None:
            self.progress_dialog.setValue(val)
            self.progress_dialog.setLabelText(text)
            QApplication.processEvents()

    def start_simulation(self):
        self.apply_parameters_and_reset_view()
        if not self.simulatore.blocchi:
            return

        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.reset_button.setEnabled(False)
        self.load_csv_button.setEnabled(False)
        self.save_output_button.setEnabled(False)
        self.report_button.setEnabled(False)
        self.apply_params_button.setEnabled(False)

        self.progress_dialog = QProgressDialog("Avvio calcolo stocastico v65...", "Annulla", 0, 100, self)
        self.progress_dialog.setWindowTitle("Avanzamento Simulazione Batch")
        self.progress_dialog.setMinimumWidth(450)
        self.progress_dialog.setWindowModality(Qt.WindowModal)
        self.progress_dialog.setAutoClose(True)
        self.progress_dialog.setAutoReset(True)
        self.progress_dialog.canceled.connect(self.stop_simulation)
        self.progress_dialog.show()
        QApplication.processEvents()

        self.simulatore.reset_state()
        self.worker = SimulazioneWorker(self.simulatore)
        self.worker.aggiornamento_grafica.connect(self.update_simulation_gui)
        self.worker.progresso_aggiornato.connect(self.update_progress_dialog)
        self.worker.simulazione_terminata.connect(self.on_simulation_finished)
        self.worker.start()

    def stop_simulation(self):
        if self.worker is not None:
            self.worker.stop()
            self.worker = None
        if self.progress_dialog is not None:
            self.progress_dialog.close()

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.reset_button.setEnabled(True)
        self.load_csv_button.setEnabled(True)
        self.save_output_button.setEnabled(True)
        self.report_button.setEnabled(True)
        self.apply_params_button.setEnabled(True)

    def reset_simulation(self):
        self.stop_simulation()
        self.simulatore.set_default_parameters()
        self.csv_status_label.setText("Nessun CSV (Usa valori GUI)")
        self.csv_status_label.setStyleSheet("color: #7F8C8D; font-style: italic;")
        self.update_input_fields()
        self.simulatore.initialize_simulation_state()
        self.draw_initial_state()

    def update_simulation_gui(self):
        step_campionamento = 2
        max_display = len(self.massi_grafici)
        for i in range(max_display):
            blocco = self.simulatore.blocchi[i]
            if blocco.posizioni_x and blocco.posizioni_y:
                self.massi_grafici[i].set_data([blocco.posizioni_x[-1]], [blocco.posizioni_y[-1]])
                min_len = min(len(blocco.posizioni_x), len(blocco.posizioni_y))
                if min_len > 0:
                    self.tracce_grafiche[i].set_data(
                        blocco.posizioni_x[:min_len:step_campionamento],
                        blocco.posizioni_y[:min_len:step_campionamento]
                    )
        self.canvas.draw_idle()

    def on_simulation_finished(self, completed):
        self.update_simulation_gui()
        self.stop_simulation()
        log_filename = self.simulatore.esporta_log_debug_automatico()

        if completed:
            arrestati = [b for b in self.simulatore.blocchi if "Arrestato" in b.final_status]
            msg = f"Simulazione completata ({len(self.simulatore.blocchi)} lanci) in {self.simulatore.tempo_corrente:.2f} s."
            if arrestati:
                x_arr_list = [b.posizioni_x[-1] for b in arrestati]
                runout_95 = np.percentile(x_arr_list, 95)
                media_salti = np.mean([b.num_salti for b in arrestati])
                msg += f"\nBlocchi arrestati: {len(arrestati)} / {len(self.simulatore.blocchi)}"
                msg += f"\nMedia salti per blocco: {media_salti:.1f}"
                msg += f"\nRunout al 95° percentile (NTC 2018): X = {runout_95:.2f} m"
            if log_filename:
                msg += f"\n\nReport salvato in:\n{log_filename}"
            QMessageBox.information(self, "Simulazione Terminata", msg)

    def load_pendio_csv(self):
        fname, _ = QFileDialog.getOpenFileName(self, "Carica CSV Pendio", "", "CSV Files (*.csv)")
        if fname:
            if self.simulatore.carica_dati_csv(fname):
                self.csv_status_label.setText(f"CSV Attivo: {os.path.basename(fname)}")
                self.csv_status_label.setStyleSheet("color: #27AE60; font-weight: bold;")
                self.update_csv_gui_status()
                self.simulatore.initialize_simulation_state()
                self.aggiorna_etichetta_stima()
                self.draw_initial_state()
            else:
                QMessageBox.warning(self, "Errore", "Impossibile leggere il file CSV del pendio.")

    def save_output_csv_file(self):
        if not any(blocco.output_data for blocco in self.simulatore.blocchi):
            return
        fname, _ = QFileDialog.getSaveFileName(self, "Salva Output", "output_simulazione.csv", "CSV Files (*.csv)")
        if fname:
            self.simulatore.salva_output_csv(fname)

    def show_final_results_summary(self):
        arrestati = [b for b in self.simulatore.blocchi if "Arrestato" in b.final_status]
        if not arrestati:
            QMessageBox.information(self, "Report Statistico NTC", "Nessun blocco arrestato da analizzare.")
            return

        x_arr_list = [b.posizioni_x[-1] for b in arrestati]
        runout_95 = np.percentile(x_arr_list, 95)

        fig, ax = plt.subplots(figsize=(10, 6))
        ax.hist(x_arr_list, bins=25, color='#3498DB', edgecolor='black', alpha=0.7)
        ax.axvline(runout_95, color='#E74C3C', linestyle='--', linewidth=2.5, label=f'95° Percentile Runout = {runout_95:.2f} m')

        ax.set_title("Analisi Statistica Runout (NTC 2018 - 95° Percentile)", fontsize=14, weight='bold', pad=15)
        ax.set_xlabel("Posizione X di Arresto (m)", fontsize=12)
        ax.set_ylabel("Frequenza (Numero di Blocchi)", fontsize=12)
        ax.grid(True, linestyle=':', alpha=0.6)
        ax.legend(fontsize=12)
        plt.tight_layout()
        plt.show()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_window = MainWindow()
    main_window.show()
    sys.exit(app.exec_())

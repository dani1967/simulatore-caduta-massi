# rockfall_simulation_core.py (Versione Finale)
import numpy as np
from scipy.interpolate import interp1d
import pandas as pd
import random

# --- Parametri della simulazione (valori predefiniti globali) ---
G_DEFAULT = 9.81
DENSITA_ARIA_DEFAULT = 1.225
PASSO_SALVATAGGIO_OUTPUT_DEFAULT = 5.0 # Salva un punto ogni 5 metri di avanzamento orizzontale
SOGLIA_VELOCITA_ARRESTO = 0.1 # m/s
SOGLIA_DISTANZA_PENDIO_ARRESTO = 0.05 # m
SOGLIA_MARGINE_FINE_PENDIO_X = 5.0 # m
SOGLIA_PROFONDITA_FUORI_PENDIO_Y = -100.0 # m

class BloccoMasso:
    def __init__(self, id_masso, x0, y0, volume, densita, coeff_attrito_volvimento, coeff_drag_aria, coeff_restituzione_normale_masso, coeff_restituzione_tangenziale_masso):
        self.id_masso = id_masso
        self.forma = "Sferica"
        
        self.volume = volume
        self.densita = densita
        self.massa = self.volume * self.densita
        self.raggio_equivalente = ( (3/4) * (self.volume/np.pi) )**(1/3)
        self.momento_inerzia = (2/5) * self.massa * self.raggio_equivalente**2
        
        # Variabili di stato
        self.x = x0
        self.y = y0
        self.vx = 0.0
        self.vy = 0.0
        self.omega = 0.0 # velocità angolare
        
        self.is_active = True # True se il masso è in movimento
        self.stato_finale = "In Corso"
        self.tipo_movimento = "caduta libera" # o "rotolamento"
        self.output_data = [] # Per memorizzare i risultati di output
        self.last_saved_x = x0 # Per gestire il passo di salvataggio
        self.path_history = [(x0, y0)] # NUOVO: per la traccia di caduta
        
        # Proprietà fisiche
        self.coeff_attrito_volvimento = coeff_attrito_volvimento
        self.coeff_drag_aria = coeff_drag_aria
        self.coeff_restituzione_normale_masso = coeff_restituzione_normale_masso
        self.coeff_restituzione_tangenziale_masso = coeff_restituzione_tangenziale_masso


class SimulatoreCadutaMassi:
    def __init__(self, params):
        self.num_massi = params['num_massi']
        self.dt = params['dt']
        self.tempo_totale_max = params['tempo_totale_max']
        self.x0 = params['x0']
        self.y_iniziale_offset = params['y_iniziale_offset']
        self.densita_min = params['densita_min']
        self.densita_max = params['densita_max']
        self.volume_min = params['volume_min']
        self.volume_max = params['volume_max']
        self.coeff_attrito_volvimento_min = params['coeff_attrito_volvimento_min']
        self.coeff_attrito_volvimento_max = params['coeff_attrito_volvimento_max']
        self.coeff_drag_aria_min = params['coeff_drag_aria_min']
        self.coeff_drag_aria_max = params['coeff_drag_aria_max']
        
        # Parametri del pendio
        self.pendio_x = params['pendio_x']
        self.pendio_y = params['pendio_y']
        
        # Coefficienti di restituzione puntuali
        self.pendio_r_normale = params['pendio_r_normale']
        self.pendio_r_tangenziale = params['pendio_r_tangenziale']
        
        self.pendio_func = interp1d(self.pendio_x, self.pendio_y, kind='linear', fill_value="extrapolate")
        self.r_normale_func = interp1d(self.pendio_x, self.pendio_r_normale, kind='linear', fill_value="extrapolate")
        self.r_tangenziale_func = interp1d(self.pendio_x, self.pendio_r_tangenziale, kind='linear', fill_value="extrapolate")
        
        self.g = G_DEFAULT
        self.densita_aria = DENSITA_ARIA_DEFAULT
        self.passo_salvataggio_output = PASSO_SALVATAGGIO_OUTPUT_DEFAULT
        self.soglia_velocita_arresto = SOGLIA_VELOCITA_ARRESTO
        self.soglia_distanza_pendio_arresto = SOGLIA_DISTANZA_PENDIO_ARRESTO
        self.soglia_margine_fine_pendio_x = SOGLIA_MARGINE_FINE_PENDIO_X
        self.soglia_profondita_fuori_pendio_y = SOGLIA_PROFONDITA_FUORI_PENDIO_Y

        self.tempo_corrente = 0.0
        self.blocchi = []
        self.y_riferimento_energia = self.pendio_y.min() - 10.0
        self.totale_output_df = pd.DataFrame()


    def genera_massi(self):
        for i in range(self.num_massi):
            volume = random.uniform(self.volume_min, self.volume_max)
            densita = random.uniform(self.densita_min, self.densita_max)
            attrito_vol = random.uniform(self.coeff_attrito_volvimento_min, self.coeff_attrito_volvimento_max)
            drag_aria = random.uniform(self.coeff_drag_aria_min, self.coeff_drag_aria_max)

            coeff_r_normale_masso = random.uniform(self.r_normale_func.y.min(), self.r_normale_func.y.max())
            coeff_r_tangenziale_masso = random.uniform(self.r_tangenziale_func.y.min(), self.r_tangenziale_func.y.max())

            r_equiv_temp = ( (3/4) * (volume/np.pi) )**(1/3)
            y0 = self.pendio_func(self.x0) + r_equiv_temp + self.y_iniziale_offset
            
            blocco = BloccoMasso(
                id_masso=i + 1, x0=self.x0, y0=y0, volume=volume, densita=densita,
                coeff_attrito_volvimento=attrito_vol, coeff_drag_aria=drag_aria,
                coeff_restituzione_normale_masso=coeff_r_normale_masso,
                coeff_restituzione_tangenziale_masso=coeff_r_tangenziale_masso
            )
            self.blocchi.append(blocco)

    def esegui_passo_simulazione(self):
        self.tempo_corrente += self.dt
        
        for blocco in self.blocchi:
            if not blocco.is_active:
                continue

            # Check per l'arresto
            if self._controlla_arresto(blocco):
                continue
                
            # Interazione con il pendio
            y_pendio = self.pendio_func(blocco.x)
            if blocco.y <= y_pendio + self.soglia_distanza_pendio_arresto:
                blocco.tipo_movimento = "rotolamento/rimbalzo"
                self._gestisci_impatto(blocco)
            else:
                blocco.tipo_movimento = "caduta libera"
                self._simula_caduta_libera(blocco)
            
            # NUOVO: aggiunge la posizione alla cronologia del percorso
            blocco.path_history.append((blocco.x, blocco.y))
            self._salva_output_blocco(blocco)

        if self.tempo_corrente > self.tempo_totale_max or all(not b.is_active for b in self.blocchi):
            return False # Fine simulazione
        return True


    def _simula_caduta_libera(self, blocco):
        # Calcolo delle forze
        # Gravità
        ay = -self.g
        ax = 0.0
        
        # Drag d'aria
        v_abs = np.sqrt(blocco.vx**2 + blocco.vy**2)
        if v_abs > 0:
            area_frontale = np.pi * blocco.raggio_equivalente**2
            f_drag = 0.5 * self.densita_aria * area_frontale * blocco.coeff_drag_aria * v_abs**2
            ax -= (f_drag * blocco.vx / v_abs) / blocco.massa
            ay -= (f_drag * blocco.vy / v_abs) / blocco.massa

        # Integrazione di Eulero
        blocco.vx += ax * self.dt
        blocco.vy += ay * self.dt
        blocco.x += blocco.vx * self.dt
        blocco.y += blocco.vy * self.dt


    def _gestisci_impatto(self, blocco):
        # Trova la pendenza del pendio nel punto di contatto (usando derivata numerica)
        h = 0.1 # piccolo step per la derivata
        m_pendio = (self.pendio_func(blocco.x + h) - self.pendio_func(blocco.x - h)) / (2 * h)
        theta_pendio = np.arctan(m_pendio)

        # Matrice di rotazione per trasformare le velocità in sistema di riferimento del pendio
        cos_theta = np.cos(theta_pendio)
        sin_theta = np.sin(theta_pendio)
        v_norm = -blocco.vx * sin_theta + blocco.vy * cos_theta
        v_tang = blocco.vx * cos_theta + blocco.vy * sin_theta
        
        # Ottieni i coefficienti di restituzione dal pendio
        if blocco.x < self.r_normale_func.x.min() or blocco.x > self.r_normale_func.x.max():
             r_n = self.r_normale_func.y[0] if blocco.x < self.r_normale_func.x.min() else self.r_normale_func.y[-1]
             r_t = self.r_tangenziale_func.y[0] if blocco.x < self.r_tangenziale_func.x.min() else self.r_tangenziale_func.y[-1]
        else:
             r_n = self.r_normale_func(blocco.x).item()
             r_t = self.r_tangenziale_func(blocco.x).item()

        # Applicazione dei coefficienti di restituzione
        v_norm_new = -v_norm * r_n
        v_tang_new = v_tang * r_t
        
        # Rotazione inversa per tornare al sistema di riferimento globale
        blocco.vx = v_tang_new * cos_theta - v_norm_new * sin_theta
        blocco.vy = v_tang_new * sin_theta + v_norm_new * cos_theta

        # Aggiornamento posizione per evitare di rimanere "sotto" la linea
        y_pendio = self.pendio_func(blocco.x)
        blocco.y = y_pendio + blocco.raggio_equivalente


    def _controlla_arresto(self, blocco):
        # Condizioni di arresto
        is_arresto_su_pendio = (
            blocco.tipo_movimento == "rotolamento/rimbalzo" and
            np.sqrt(blocco.vx**2 + blocco.vy**2) < self.soglia_velocita_arresto
        )
        is_fuori_pendio = (
            blocco.x > self.pendio_x.max() + self.soglia_margine_fine_pendio_x
        )
        is_troppo_profondo = (
            blocco.y < self.soglia_profondita_fuori_pendio_y
        )
        
        if is_arresto_su_pendio:
            blocco.is_active = False
            blocco.stato_finale = "Fermato su pendio"
            return True
        if is_fuori_pendio:
            blocco.is_active = False
            blocco.stato_finale = "Oltre la fine del pendio"
            return True
        if is_troppo_profondo:
            blocco.is_active = False
            blocco.stato_finale = "Precipitato"
            return True
        
        return False

    def _salva_output_blocco(self, blocco):
        is_last_step = not blocco.is_active and (not blocco.output_data or blocco.stato_finale != blocco.output_data[-1].get('Stato'))
        
        if blocco.x >= blocco.last_saved_x + self.passo_salvataggio_output or is_last_step:
            e_cinetica = 0.5 * blocco.massa * (blocco.vx**2 + blocco.vy**2) + 0.5 * blocco.momento_inerzia * blocco.omega**2
            e_potenziale = blocco.massa * self.g * (blocco.y - self.y_riferimento_energia)

            blocco.output_data.append({
                'ID_Masso': blocco.id_masso, 'Tempo': self.tempo_corrente,
                'Pos X': blocco.x, 'Pos Y': blocco.y,
                'Vx': blocco.vx, 'Vy': blocco.vy,
                'E_cin': e_cinetica, 'E_pot': e_potenziale,
                'Stato': "In Corso" if blocco.is_active else blocco.stato_finale
            })
            blocco.last_saved_x = blocco.x

    def salva_output_csv(self, filename):
        all_data = []
        for blocco in self.blocchi:
            all_data.extend(blocco.output_data)
        
        if all_data:
            df = pd.DataFrame(all_data)
            df.to_csv(filename, index=False)
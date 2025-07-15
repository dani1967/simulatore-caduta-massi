## rockfall_simulation_core_forma.py
import numpy as np
import random

# Importa le classi e le costanti dal file core
from rockfall_simulation_core import SimulatoreCadutaMassi, BloccoMasso


# --- NUOVE CLASSI PER MASSI CON FORMA SPECIFICA ---

class BloccoMassoPrismatico(BloccoMasso):
    def __init__(self, id_masso, x0, y0, densita, coeff_attrito_volvimento, coeff_drag_aria, 
                 coeff_restituzione_normale_masso, coeff_restituzione_tangenziale_masso, 
                 lunghezza, larghezza, altezza):
        
        self.forma = "Prismatica"
        self.lunghezza = lunghezza
        self.larghezza = larghezza
        self.altezza = altezza
        
        volume_calcolato = self.lunghezza * self.larghezza * self.altezza
        
        super().__init__(id_masso, x0, y0, volume_calcolato, densita, coeff_attrito_volvimento, coeff_drag_aria,
                         coeff_restituzione_normale_masso, coeff_restituzione_tangenziale_masso)
        
        self.raggio_equivalente = min(self.lunghezza, self.larghezza, self.altezza) / 2.0
        self.momento_inerzia = (1/12) * self.massa * (self.altezza**2 + self.lunghezza**2)

    def area_sezione_trasversale(self):
        return max(self.lunghezza * self.larghezza, self.lunghezza * self.altezza, self.larghezza * self.altezza)


class BloccoMassoLenticolare(BloccoMasso):
    def __init__(self, id_masso, x0, y0, densita, coeff_attrito_volvimento, coeff_drag_aria,
                 coeff_restituzione_normale_masso, coeff_restituzione_tangenziale_masso,
                 raggio_maggiore, raggio_minore):

        self.forma = "Lenticolare"
        self.raggio_maggiore = raggio_maggiore
        self.raggio_minore = raggio_minore

        volume_calcolato = (4/3) * np.pi * self.raggio_maggiore * self.raggio_maggiore * self.raggio_minore

        super().__init__(id_masso, x0, y0, volume_calcolato, densita, coeff_attrito_volvimento, coeff_drag_aria,
                         coeff_restituzione_normale_masso, coeff_restituzione_tangenziale_masso)

        self.raggio_equivalente = self.raggio_minore
        self.momento_inerzia = (1/5) * self.massa * (self.raggio_maggiore**2 + self.raggio_maggiore**2)
    
    def area_sezione_trasversale(self):
        return np.pi * self.raggio_maggiore * self.raggio_maggiore


class SimulatoreCadutaMassiForma(SimulatoreCadutaMassi):
    def __init__(self, params):
        super().__init__(params)

    def genera_massi(self):
        self.blocchi = []
        p = self.params
        forma = p['forma_blocco']

        for i in range(p['num_massi']):
            densita = random.uniform(p['densita_min'], p['densita_max'])
            x0 = p['x0'] + random.uniform(-1.0, 1.0)

            common_args = {
                'id_masso': i + 1, 'x0': x0, 'densita': densita,
                'coeff_attrito_volvimento': random.uniform(p.get('coeff_attrito_volvimento_min', 0.03), p.get('coeff_attrito_volvimento_max', 0.07)),
                'coeff_drag_aria': random.uniform(p.get('coeff_drag_aria_min', 0.4), p.get('coeff_drag_aria_max', 0.6)),
                'coeff_restituzione_normale_masso': random.uniform(p['coeff_restituzione_normale_min'], p['coeff_restituzione_normale_max']),
                'coeff_restituzione_tangenziale_masso': random.uniform(p['coeff_restituzione_tangenziale_min'], p['coeff_restituzione_tangenziale_max'])
            }

            blocco = None
            if forma == "Prismatica":
                blocco_args = {
                    'lunghezza': random.uniform(p['lunghezza_min'], p['lunghezza_max']),
                    'larghezza': random.uniform(p['larghezza_min'], p['larghezza_max']),
                    'altezza': random.uniform(p['altezza_min'], p['altezza_max']),
                }
                r_equiv_temp = min(blocco_args.values()) / 2.0
                common_args['y0'] = self.pendio_func(x0) + r_equiv_temp + p['y_iniziale_offset']
                blocco = BloccoMassoPrismatico(**common_args, **blocco_args)

            elif forma == "Lenticolare":
                blocco_args = {
                    'raggio_maggiore': random.uniform(p['raggio_magg_min'], p['raggio_magg_max']),
                    'raggio_minore': random.uniform(p['raggio_min_min'], p['raggio_min_max']),
                }
                r_equiv_temp = blocco_args['raggio_minore']
                common_args['y0'] = self.pendio_func(x0) + r_equiv_temp + p['y_iniziale_offset']
                blocco = BloccoMassoLenticolare(**common_args, **blocco_args)
            
            else: # "Sferica"
                volume = random.uniform(p['volume_min'], p['volume_max'])
                common_args['volume'] = volume
                r_equiv_temp = (volume * 3 / (4 * np.pi))**(1/3)
                common_args['y0'] = self.pendio_func(x0) + r_equiv_temp + p['y_iniziale_offset']
                blocco = BloccoMasso(**common_args)

            self.blocchi.append(blocco)
"""!
@file TastierinoNumerico.py
@brief Driver MicroPython non bloccante per tastierino a membrana 4x4 (B08CSRKKVJ).
@details
Il modulo gestisce una matrice di 16 tasti (4 righe x 4 colonne) con:
 - debounce software basato sulla stabilità del segnale;
 - eventi di pressione, ripetizione e rilascio;
 - utilizzo non bloccante (polling, Timer o asyncio).

Principio di funzionamento: le righe sono configurate come uscite e vengono
portate ad una ad una a livello ALTO; le colonne sono ingressi con pull-down
interno. Se un tasto è premuto, la sua colonna legge 1 mentre la riga
corrispondente è attiva.

@par Collegamento consigliato su ESP32-S3
| Funzione  | GPIO consigliati |
|-----------|------------------|
| Righe R1-R4  | 4, 5, 6, 7     |
| Colonne C1-C4 | 15, 16, 17, 18 |

@warning Sull'ESP32-S3 evitare i GPIO 0, 3, 45, 46 (strapping pin), 19 e 20
(USB), 43 e 44 (UART0/REPL) e i GPIO 26-32 (flash/PSRAM; su moduli con PSRAM
octal anche 33-37).

@par Esempio minimo
@code{.py}
from TastierinoNumerico import TastierinoNumerico
import time

kp = TastierinoNumerico(row_pins=[18,17,16,15], col_pins=[7,6,5,4])

while True:
    key = kp.get_key()
    if key:
        print("Premuto:", key)
    time.sleep_ms(5)
@endcode

@author  (inserire autore)
@version 1.0
@date    2026
"""

from machine import Pin
import time


class TastierinoNumerico:
    """!
    @brief Gestione non bloccante di un tastierino matriciale 4x4.

    @details
    La classe espone tre livelli di utilizzo:
     - scan(): lettura istantanea, senza filtri;
     - update(): macchina a stati con debounce che restituisce eventi
       (@c 'press', @c 'repeat', @c 'release');
     - get_key() / wait_for_key(): interfacce semplificate che restituiscono
       solo il carattere del tasto.

    @note update() (e quindi get_key()) va chiamato frequentemente, idealmente
    ogni 5-10 ms. Se viene chiamato più lentamente di @c debounce_ms, la
    pressione verrà comunque rilevata ma con latenza maggiore.

    @note Viene rilevato un solo tasto alla volta: se ne sono premuti più
    d'uno, scan() restituisce il primo trovato (ordine riga per riga, da
    sinistra a destra).

    @par Esempio con auto-repeat
    @code{.py}
    kp = TastierinoNumerico([4, 5, 6, 7], [15, 16, 17, 18],
                   debounce_ms=30, repeat_delay_ms=500, repeat_ms=100)
    @endcode

    @par Esempio con eventi di pressione/rilascio
    @code{.py}
    ev = kp.update()
    if ev:
        tipo, tasto = ev
        if tipo == 'press':
            print("Giù:", tasto)
        elif tipo == 'release':
            print("Su:", tasto)
    @endcode

    @par Esempio con Timer hardware (ESP32)
    @code{.py}
    from machine import Timer

    coda = []
    def _tick(t):
        k = kp.get_key()
        if k and len(coda) < 16:
            coda.append(k)

    Timer(0).init(period=10, mode=Timer.PERIODIC, callback=_tick)
    @endcode
    @note Sull'ESP32 i timer virtuali (id -1) non sono supportati: usare
    un id hardware da 0 a 3.

    @par Esempio con asyncio
    @code{.py}
    import asyncio

    async def keypad_task(kp):
        while True:
            k = kp.get_key()
            if k:
                print("Premuto:", k)
            await asyncio.sleep_ms(10)
    @endcode
    """

    ## @brief Mappa di default dei tasti (righe x colonne).
    DEFAULT_KEYS = [
        ['1', '2', '3', 'A'],
        ['4', '5', '6', 'B'],
        ['7', '8', '9', 'C'],
        ['*', '0', '#', 'D'],
    ]

    def __init__(self, row_pins, col_pins, keys=None, debounce_ms=30,
                 repeat_delay_ms=None, repeat_ms=None):
        """!
        @brief Costruttore: configura i GPIO e lo stato interno.

        @param row_pins        Lista/tupla di 4 numeri GPIO collegati alle righe
                               (configurati come uscite, livello iniziale basso).
        @param col_pins        Lista/tupla di 4 numeri GPIO collegati alle colonne
                               (configurati come ingressi con pull-down interno).
        @param keys            Matrice 4x4 di caratteri personalizzata
                               (opzionale). Se omessa si usa DEFAULT_KEYS.
        @param debounce_ms     Tempo in ms per cui una lettura deve restare
                               invariata per essere considerata valida.
                               Tipico: 20-30 ms.
        @param repeat_delay_ms Ritardo in ms prima del primo evento @c 'repeat'
                               a tasto premuto. Se @c None l'auto-repeat è
                               disattivato.
        @param repeat_ms       Intervallo in ms tra due eventi @c 'repeat'
                               successivi. Se omesso vale 100 ms. Ignorato
                               quando @p repeat_delay_ms è @c None.

        @throws ValueError Se @p row_pins o @p col_pins non contengono
                           esattamente 4 elementi.
        """
        if len(row_pins) != 4 or len(col_pins) != 4:
            raise ValueError("Servono 4 pin per le righe e 4 per le colonne.")

        ## @brief Matrice dei caratteri associati ai tasti.
        self.keys = keys if keys else self.DEFAULT_KEYS
        ## @brief Tempo di stabilità richiesto per il debounce (ms).
        self.debounce_ms = debounce_ms
        ## @brief Ritardo prima del primo auto-repeat (ms), None = disattivato.
        self.repeat_delay_ms = repeat_delay_ms
        ## @brief Intervallo tra due auto-repeat (ms).
        self.repeat_ms = repeat_ms if repeat_ms else 100

        ## @brief Pin delle righe (uscite).
        self.rows = [Pin(p, Pin.OUT, value=0) for p in row_pins]
        ## @brief Pin delle colonne (ingressi con pull-down).
        self.cols = [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in col_pins]

        self._candidate = None      # ultimo tasto letto da scan()
        self._candidate_since = 0   # istante (ticks_ms) da cui la lettura è invariata
        self._stable = None         # tasto attualmente considerato premuto
        self._next_repeat = 0       # istante del prossimo auto-repeat

    def scan(self):
        """!
        @brief Esegue una scansione istantanea della matrice, senza debounce.

        @details
        Per ogni riga: la porta a livello alto, attende 5 us per la
        stabilizzazione del segnale, legge le 4 colonne e la riporta a livello
        basso. Alla prima colonna a 1 interrompe la scansione.

        @return Il carattere del tasto premuto (str) oppure @c None se nessun
                tasto è premuto.

        @note Il metodo è pubblico per diagnostica e test, ma nell'uso normale
        è preferibile update() o get_key().
        """
        for r_idx, row in enumerate(self.rows):
            row.value(1)
            time.sleep_us(5)  # stabilizzazione del segnale
            for c_idx, col in enumerate(self.cols):
                if col.value():
                    row.value(0)
                    return self.keys[r_idx][c_idx]
            row.value(0)
        return None

    def update(self):
        """!
        @brief Aggiorna la macchina a stati del tastierino (non bloccante).

        @details
        Va chiamato periodicamente. A ogni chiamata esegue una scansione e
        applica il debounce: un cambiamento viene accettato solo dopo che la
        lettura è rimasta invariata per almeno @c debounce_ms.

        @return Una tupla @c (tipo, tasto) oppure @c None se non ci sono eventi:
                - @c ('press', tasto): nuova pressione confermata;
                - @c ('repeat', tasto): ripetizione a tasto premuto
                  (solo se @c repeat_delay_ms è impostato);
                - @c ('release', tasto): rilascio confermato.

        @note Restituisce al massimo un evento per chiamata. Il metodo non
        alloca memoria significativa e non blocca (salvo i 5-20 us della
        scansione), quindi è adatto anche a callback di Timer.
        """
        now = time.ticks_ms()
        raw = self.scan()

        # La lettura è cambiata: riparte il timer di stabilità
        if raw != self._candidate:
            self._candidate = raw
            self._candidate_since = now
            return None

        # Lo stato è stabile abbastanza a lungo?
        if time.ticks_diff(now, self._candidate_since) >= self.debounce_ms:
            if self._candidate != self._stable:
                old = self._stable
                self._stable = self._candidate
                if self._stable is not None:
                    if self.repeat_delay_ms is not None:
                        self._next_repeat = time.ticks_add(now, self.repeat_delay_ms)
                    return ('press', self._stable)
                return ('release', old)

            # Auto-repeat opzionale
            if (self._stable is not None and self.repeat_delay_ms is not None
                    and time.ticks_diff(now, self._next_repeat) >= 0):
                self._next_repeat = time.ticks_add(now, self.repeat_ms)
                return ('repeat', self._stable)

        return None

    def get_key(self):
        """!
        @brief Restituisce il tasto solo al momento della pressione.

        @details
        Wrapper di update() che ignora gli eventi di rilascio. Se
        l'auto-repeat è attivo restituisce il tasto anche per gli eventi
        @c 'repeat'.

        @return Il carattere del tasto (str) oppure @c None se non ci sono
                nuove pressioni.
        """
        ev = self.update()
        if ev and ev[0] in ('press', 'repeat'):
            return ev[1]
        return None

    def wait_for_key(self, poll_ms=5):
        """!
        @brief Attende (in modo bloccante) la pressione di un tasto.

        @param poll_ms Intervallo in ms tra due interrogazioni del tastierino.
                       Default 5 ms.

        @return Il carattere del tasto premuto (str).

        @warning Il metodo blocca l'esecuzione finché non viene premuto un
        tasto. Non usarlo in callback, in task asyncio o dove serve
        reattività: preferire get_key().
        """
        while True:
            key = self.get_key()
            if key is not None:
                return key
            time.sleep_ms(poll_ms)
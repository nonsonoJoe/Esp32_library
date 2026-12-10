from machine import Pin
from Validator import Validator

"""
from time import sleep_ms
from SensoreMagnetico import SensoreMagnetico   # modifica con il nome reale del tuo file

PIN_DO = 4   # modifica in base al cablaggio

sensore = SensoreMagnetico(PIN_DO)
# Se i messaggi risultano invertiti, prova:
# sensore = SensoreMagnetico(PIN_DO, attivo_alto=False)

print("=== TEST SENSORE MAGNETICO ===")
print("Livello a riposo (senza magnete):", sensore.read())
print("Avvicina e allontana un magnete dal sensore (Ctrl+C per uscire)\n")

stato_precedente = None
cambi = 0

try:
    while True:
        raw = sensore.read()
        presente = sensore.magnete_presente()

        # Stampa solo quando lo stato cambia
        if presente != stato_precedente:
            if presente:
                print("MAGNETE PRESENTE  (raw =", raw, ")")
            else:
                print("Nessun magnete    (raw =", raw, ")")
            stato_precedente = presente
            cambi += 1

        sleep_ms(100)
except KeyboardInterrupt:
    print("\nTest terminato. Cambi di stato rilevati:", cambi)
    if cambi <= 1:
        print("Nessun cambio: controlla cablaggio, alimentazione (3V3) e trimmer.")
"""
class SensoreMagnetico:
    """!
    @brief Questa classe modella un sensore di Hall magnetico (modulo Keyes KT0193F) usato solo tramite l'uscita digitale.
    @details L'uscita digitale (DO) è prodotta da un comparatore la cui soglia si regola con il
    trimmer presente sul modulo. Segnala solo "campo presente / assente", senza indicare l'intensità.
    Espone il costruttore SensoreMagnetico(n, attivo_alto) e i metodi read() e magnete_presente().
    Alimentare il modulo a 3V3.
    """

    def __init__(self, n, attivo_alto=True):
        """!
        @brief Inizializza una nuova istanza.
        @param n Il numero del pin connesso all'uscita digitale (DO) del modulo.
        @param attivo_alto Se True, DO a livello alto significa campo presente (come nel codice Keyes). Se False, è il contrario.
        @exception ValueError se il pin non è utilizzabile come ingresso.
        """
        val = Validator()
        val.valida(n, (Validator.INGRESSO,))
        ## Pin dell'uscita digitale
        self._pin = Pin(n, Pin.IN)
        ## True se il livello alto di DO significa campo presente
        self._attivo_alto = attivo_alto

    def read(self):
        """!
        @brief Legge direttamente il livello logico dell'uscita digitale.
        @details Il valore è quello grezzo del pin, senza tener conto di attivo_alto.
        @return 1 se il pin è a livello alto, 0 se è a livello basso.
        """
        return self._pin.value()

    def magnete_presente(self):
        """!
        @brief Legge l'uscita digitale del modulo.
        @details La distanza a cui il sensore scatta si regola con il trimmer sul modulo.
        @return True se il modulo segnala la presenza di un campo magnetico.
        """
        livello = self.read()
        return livello == 1 if self._attivo_alto else livello == 0
from machine import Pin
from Validator import Validator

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
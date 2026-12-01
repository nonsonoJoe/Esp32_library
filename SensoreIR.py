"""!
@file sensore_ir.py
@brief Driver MicroPython per sensore IR di evitamento ostacoli (ESP32-S3).
"""

from machine import Pin
from Validator import Validator

class SensoreIR:
    """!
    @brief Sensore a infrarossi per evitamento ostacoli (uscita digitale).

    Il modulo ha un solo pin di uscita (OUT):
      - un livello del segnale indica "ostacolo presente";
      - l'altro livello indica "nessun ostacolo".

    Nella maggior parte dei moduli (tipo FC-51) l'uscita va a LOW (0)
    quando c'e' un ostacolo. Se il modulo si comporta al contrario,
    creare l'oggetto con attivo_basso=False.

    @par Esempio
    @code
    sensore = SensoreIR(pin=25)
    if sensore.ostacolo_rilevato():
        print("Ostacolo!")
    @endcode
    """

    def __init__(self, pin, attivo_basso=True):
        """!
        @brief Costruttore: configura il pin del sensore come ingresso.

        @param pin Numero del GPIO collegato all'uscita OUT del sensore.
        @param attivo_basso True se l'uscita vale 0 quando c'e' un ostacolo
               (comportamento tipico), False se vale 1.
        """
        ## Pin di ingresso collegato all'uscita OUT del sensore
        val=Validator()
        val.valida(pin,(Validator.INGRESSO,))
        self._pin = Pin(pin, Pin.IN)
        ## Logica del segnale: True se l'ostacolo corrisponde al livello basso
        self._attivo_basso = attivo_basso

    def leggi_raw(self):
        """!
        @brief Legge il valore grezzo del pin, senza interpretarlo.

        @return int Valore letto: 0 (livello basso) oppure 1 (livello alto).
        """
        return self._pin.value()

    def ostacolo_rilevato(self):
        """!
        @brief Indica se il sensore rileva un ostacolo.

        Tiene conto della logica impostata con il parametro attivo_basso.

        @return bool True se c'e' un ostacolo, False altrimenti.
        """
        valore = self._pin.value()
        if self._attivo_basso:
            return valore == 0
        return valore == 1
from machine import Pin, time_pulse_us
from time import sleep_us, sleep_ms
from Validator import Validator
from Cronometro import Cronometro


class SensoreUS:
    """!
    @brief Sensore a ultrasuoni HC-SR04 per misurare distanze.

    @details Funzionamento del sensore:
    1. si porta il pin TRIG a livello alto per 10 microsecondi;
    2. il sensore emette un burst di ultrasuoni;
    3. il pin ECHO va a livello alto e ci resta finché l'eco non torna indietro;
    4. la durata dell'impulso su ECHO è il tempo di andata e ritorno del suono,
       quindi distanza = velocità del suono * durata / 2.

    La durata dell'impulso è misurata con machine.time_pulse_us(), che usa
    il contatore hardware e non richiede interrupt.

    @warning ECHO dell'HC-SR04 classico esce a 5 V, mentre i GPIO dell'ESP32-S3
    reggono solo 3,3 V. Servono un partitore di tensione (ad esempio 1 kohm dal
    sensore al pin e 2 kohm dal pin a GND) oppure la versione a 3,3 V (HC-SR04P).
    Il sensore va comunque alimentato a 5 V (VCC al pin 5V della scheda).

    @note Il sensore misura in modo affidabile tra circa 2 cm e 400 cm.
    Tra una misura e l'altra devono passare almeno 60 ms, altrimenti l'eco
    della misura precedente può disturbare quella nuova. La classe lo
    garantisce da sola, aspettando se serve.

    @code
    from machine import Pin, time_pulse_us
    from time import sleep_us, sleep_ms
    from SensoreUS import SensoreUS   # modifica con il nome reale del tuo file

    TRIG = 5   # modifica in base al cablaggio
    ECHO = 4


    def test_raw():
        
        trig = Pin(TRIG, Pin.OUT, value=0)
        echo = Pin(ECHO, Pin.IN)

        print("ECHO a riposo:", echo.value(), "(atteso 0)")

        for i in range(5):
            trig.value(0)
            sleep_us(2)
            trig.value(1)
            sleep_us(10)
            trig.value(0)

            durata = time_pulse_us(echo, 1, 30000)

            if durata == -2:
                print(i, "-> -2: ECHO non e' mai salito (sensore non risponde)")
            elif durata == -1:
                print(i, "-> -1: ECHO e' salito ma non e' sceso (problema su ECHO)")
            else:
                print(i, "->", durata, "us =", round(durata * 0.01715, 1), "cm")
            sleep_ms(100)


    def test_classe():
        
        sensore = SensoreUS(trig=TRIG, echo=ECHO)

        print("\nDurata impulso:")
        for _ in range(5):
            print("  durata_us =", sensore.durata_us())

        print("\nDistanza:")
        for _ in range(10):
            d = sensore.misura()
            if d is None:
                print("  nessun oggetto in range")
            else:
                print("  {:.1f} cm".format(d))
            sleep_ms(300)

        print("\nMediana su 5 campioni:", sensore.misura(campioni=5))


    print("=== TEST 1: pin e sensore (senza classe) ===")
    print("Metti un oggetto piatto a 10-30 cm dal sensore\n")
    test_raw()

    print("\n=== TEST 2: classe SensoreUS ===")
    try:
        test_classe()
    except Exception as e:
    print("Errore nella classe:", type(e).__name__, e)

    @endcode
    """

    ## Distanza massima misurabile dal sensore, in cm.
    DISTANZA_MAX_CM = 400
    ## Intervallo minimo tra due misure, in ms.
    _INTERVALLO_MS = 60
    ## Timeout dell'eco in microsecondi (un po' oltre il tempo per 400 cm).
    _TIMEOUT_US = 30000

    def __init__(self, trig, echo, temperatura=20):
        """!
        @brief Inizializza il sensore.

        @param trig  Numero del GPIO collegato al pin TRIG (uscita).
        @param echo  Numero del GPIO collegato al pin ECHO (ingresso).
        @param temperatura  Temperatura dell'aria in gradi Celsius, usata per
                            correggere la velocità del suono. Default 20.
        @exception ValueError se un pin non esiste o non ha la capacità richiesta,
                   o se trig e echo sono lo stesso pin.
        @exception TypeError se un numero di pin non è un intero.
        """
        if trig == echo:
            raise ValueError("trig ed echo devono essere pin diversi!")

        validatore = Validator()
        validatore.valida(trig, (Validator.USCITA,))
        validatore.valida(echo, (Validator.INGRESSO,))

        self._trig = Pin(trig, Pin.OUT, value=0)
        self._echo = Pin(echo, Pin.IN)
        self._cron = Cronometro()  # parte alla prima misura
        self.imposta_temperatura(temperatura)

    def imposta_temperatura(self, temperatura):
        """!
        @brief Aggiorna la temperatura usata per calcolare la velocità del suono.

        @details v = 331,3 + 0,606 * T (m/s), che equivale a
        0,03313 + 0,0000606 * T cm/us. Il valore è memorizzato già diviso per 2,
        perché il suono percorre due volte la distanza (andata e ritorno).

        @param temperatura  Temperatura in gradi Celsius.
        """
        v_cm_us = 0.03313 + 0.0000606 * temperatura
        self._cm_per_us = v_cm_us / 2

    def _attendi_intervallo(self):
        """!
        @brief Se l'ultima misura è troppo recente, attende il tempo mancante.
        """
        if self._cron.attivo() and not self._cron.scaduto(self._INTERVALLO_MS):
            sleep_ms(self._INTERVALLO_MS - self._cron.trascorso())

    def durata_us(self):
        """!
        @brief Esegue una misura e restituisce la durata dell'impulso di eco.

        @return Durata in microsecondi (int), oppure None se non è stato
        ricevuto un eco valido (nessun oggetto in range o oggetto troppo vicino).
        """
        self._attendi_intervallo()

        # Impulso di trigger: 2 us a livello basso (pulizia), poi 10 us a livello alto.
        self._trig.value(0)
        sleep_us(2)
        self._trig.value(1)
        sleep_us(10)
        self._trig.value(0)

        # time_pulse_us restituisce -2 se l'impulso non inizia entro il timeout
        # e -1 se non finisce entro il timeout.
        durata = time_pulse_us(self._echo, 1, self._TIMEOUT_US)
        self._cron.start()

        if durata < 0:
            return None
        return durata

    def misura(self, campioni=1):
        """!
        @brief Misura la distanza in centimetri.

        @details Con più campioni restituisce la mediana delle misure valide,
        che elimina le letture sporadiche errate meglio della media.

        @param campioni  Numero di misure da eseguire (>= 1). Ogni misura richiede
                         almeno 60 ms, quindi 5 campioni impiegano circa 0,3 s.
        @return Distanza in cm (float), oppure None se nessuna misura è valida
        o se la distanza supera DISTANZA_MAX_CM.
        @exception ValueError se campioni è minore di 1.
        """
        if campioni < 1:
            raise ValueError("campioni deve essere almeno 1")

        valori = []
        for _ in range(campioni):
            d = self.durata_us()
            if d is not None:
                cm = d * self._cm_per_us
                if cm <= self.DISTANZA_MAX_CM:
                    valori.append(cm)

        if not valori:
            return None

        valori.sort()
        n = len(valori)
        if n % 2:
            return valori[n // 2]
        return (valori[n // 2 - 1] + valori[n // 2]) / 2
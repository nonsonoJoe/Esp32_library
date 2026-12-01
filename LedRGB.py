from DimmableLed import DimmableLed

class RgbLed:
    """!
    @brief Questa classe modella un led RGB a catodo comune, con i tre colori regolabili in PWM.

    @details Espone il costruttore RgbLed(r,g,b) e i metodi set_rgb(), set_duty(), on(), off(),
    load(), stop(), async_execute().
    Ogni canale è un DimmableLed, quindi valgono le stesse regole: il led può essere comandato
    direttamente oppure caricando una sequenza di colori con load() ed eseguendola in modo
    non bloccante chiamando async_execute() a intervalli brevi e regolari nel loop principale.
    Se un comando manuale viene dato mentre una sequenza è in corso, alla prima chiamata di
    async_execute() il led torna al colore del passo corrente. Per dare la precedenza al
    comando manuale bisogna chiamare prima stop().

    @note Ricordati di collegare un resistore a ciascuno dei tre pin del led.
    @note Per un led ad anodo comune i valori risultano invertiti (0 = acceso al massimo).
    """
    def __init__(self,r,g,b):
        """!
        @brief Inizializza una nuova istanza e forza il led a essere spento.

        @param r Il numero del pin collegato al rosso.
        @param g Il numero del pin collegato al verde.
        @param b Il numero del pin collegato al blu.

        @exception ValueError se un pin non è valido (controllo di PuWM).
        """
        ## I tre canali, in ordine rosso, verde, blu
        self._canali=(DimmableLed(r),DimmableLed(g),DimmableLed(b))

    def set_duty(self,r,g,b):
        """!
        @brief Forza un preciso colore espresso in duty cycle.

        @param r Il duty del rosso, un intero in [0,1023].
        @param g Il duty del verde, un intero in [0,1023].
        @param b Il duty del blu, un intero in [0,1023].

        @exception ValueError se un duty è fuori range (controllo di PuWM).
        @exception TypeError se un duty non è un intero (controllo di PuWM).
        """
        for canale,d in zip(self._canali,(r,g,b)):
            canale.set_duty(d)

    def set_rgb(self,r,g,b):
        """!
        @brief Forza un preciso colore con la scala 0-255 usata da analogWrite() di Arduino.

        @param r La componente rossa, un intero in [0,255].
        @param g La componente verde, un intero in [0,255].
        @param b La componente blu, un intero in [0,255].

        @exception ValueError se una componente non è un intero in [0,255].
        """
        self.set_duty(*self.__rgb_a_duty(r,g,b))

    @staticmethod
    def __rgb_a_duty(r,g,b):
        """!
        @brief PRIVATO. Converte una terna 0-255 in una terna di duty 0-1023.

        @return Una tupla (r,g,b) di duty.

        @exception ValueError se una componente non è un intero in [0,255].
        """
        for c in (r,g,b):
            if not isinstance(c,int) or c<0 or c>255:
                raise ValueError(f"La componente {c} non è valida. Usa un intero tra 0 e 255!")
        return (r*1023//255,g*1023//255,b*1023//255)

    def on(self):
        """!
        @brief Accende il led al massimo su tutti i canali (bianco).
        """
        self.set_duty(1023,1023,1023)

    def off(self):
        """!
        @brief Spegne il led.
        """
        self.set_duty(0,0,0)

    def load(self,lista,ripeti=1):
        """!
        @brief Carica una sequenza di colori da eseguire in modo non bloccante.

        @details La sequenza è una tupla nella forma (((r1,g1,b1), tempo1), ((r2,g2,b2), tempo2), ...)
        dove ogni componente è un duty intero in [0,1023] e ogni tempo è un intero positivo in ms.
        Se era già presente una sequenza, viene sostituita senza preavviso.

        @param lista La tupla dei passi (per le dissolvenze vedi rampa()).
        @param ripeti Il numero di volte che la sequenza deve essere eseguita, dove 0 indica che deve ripetersi sempre.

        @exception ValueError se un duty non è un intero in [0,1023], se la sequenza è vuota,
        se un tempo non è positivo o se ripeti non è valido.
        """
        # Le tre sequenze hanno gli stessi tempi: i canali restano sincronizzati
        sequenze=[tuple((passo[0][i],passo[1]) for passo in lista) for i in range(3)]
        for canale,seq in zip(self._canali,sequenze):
            canale.load(seq,ripeti)

    def stop(self):
        """!
        @brief Fa dimenticare al componente la sequenza caricata e spegne il led.
        """
        for canale in self._canali:
            canale.stop()

    def async_execute(self):
        """!
        @brief Esegue la sequenza caricata in maniera non bloccante.

        @details Va chiamato ripetutamente a breve distanza dal loop principale.
        Quando la sequenza termina, il led viene spento.

        @return True se non c'è nulla in corso o se la sequenza è appena terminata,
        False se la sequenza è ancora in corso.
        """
        # Lista (non generatore) per eseguire sempre tutti e tre i canali
        esiti=[canale.async_execute() for canale in self._canali]
        return all(esiti)

    
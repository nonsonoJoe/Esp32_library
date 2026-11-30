class ESP32S3:
    """!
    @brief Descrive i GPIO dell'ESP32-S3-WROOM-1 N16R8, verifica che abbiano le caratteristiche
    richieste e segnala sulla seriale gli effetti collaterali del loro uso.
    @details Ogni pin è associato a una tupla di caratteristiche (stringhe). Le caratteristiche
    si dividono in capacità (cosa sa fare il pin) e avvisi (effetti collaterali del suo uso).
    I pin assenti dalla tabella non sono utilizzabili: 22-34 non sono esposti dal modulo e
    35-37 sono occupati dalla PSRAM octal della variante R8.
    La classe non conosce i componenti: ognuno dichiara le capacità che richiede.
    Esempi: un led richiede USCITA, un pulsante INGRESSO, un servo o un led dimmerabile
    USCITA + PWM, un LDR o un potenziometro INGRESSO + ADC1, un sensore capacitivo TOUCH.
    La classe va istanziata prima dell'uso:
        pin = ESP32S3()
        pin.valida(4, (ESP32S3.USCITA,))
    Limiti noti: il led RGB integrato della devkit (GPIO48 o GPIO38 a seconda della revisione)
    non è ancora segnalato, perché la posizione va verificata sulla scheda. Il GPIO46 è trattato
    come solo ingresso per prudenza, anche se il datasheet del modulo lo indica come I/O/T.
    """

      ## Capacità
    INGRESSO = "ingresso"
    USCITA = "uscita"
    PWM = "pwm"    # controller LEDC, instradabile su qualunque pin di uscita
    I2C = "i2c"    # SDA/SCL instradabili su qualunque pin con ingresso e uscita (GPIO matrix)
    ADC1 = "adc1"  # GPIO 1-10, sempre utilizzabile
    ADC2 = "adc2"  # GPIO 11-20, non utilizzabile mentre il Wi-Fi è attivo
    TOUCH = "touch"  # GPIO 1-14

    ## Avvisi: effetti collaterali che valida() segnala sulla seriale.
    STRAPPING = "strapping"  # il livello all'avvio influisce sul boot (GPIO 0, 3, 45, 46)
    USB = "usb"              # D- e D+ dell'USB nativa (GPIO 19, 20)
    UART0 = "uart0"          # TXD0 e RXD0, usati dai messaggi di boot della ROM (GPIO 43, 44)
    LED = "led"              # LED RGB di bordo: GPIO 38 sulla v1.1, GPIO 48 sulla v1.0

    ## Elenco delle capacità riconosciute da valida().
    _CAPACITA = (INGRESSO, USCITA, PWM, I2C, ADC1, ADC2, TOUCH)
    ## Elenco degli avvisi, a scopo documentativo: valida() li controlla uno per uno.
    _AVVISI = (STRAPPING, USB, UART0, LED)

    ## Capacità di un pin digitale generico.
    _IO = (INGRESSO, USCITA, PWM, I2C)

    ## Tabella pin -> caratteristiche (capacità e avvisi).
    _PIN = {
        0: _IO + (STRAPPING,),  # pulsante BOOT; a livello basso al reset avvia il download mode
        1: _IO + (ADC1, TOUCH),
        2: _IO + (ADC1, TOUCH),
        3: _IO + (ADC1, TOUCH, STRAPPING),  # sorgente JTAG
        4: _IO + (ADC1, TOUCH),
        5: _IO + (ADC1, TOUCH),
        6: _IO + (ADC1, TOUCH),
        7: _IO + (ADC1, TOUCH),
        8: _IO + (ADC1, TOUCH),
        9: _IO + (ADC1, TOUCH),
        10: _IO + (ADC1, TOUCH),
        11: _IO + (ADC2, TOUCH),
        12: _IO + (ADC2, TOUCH),
        13: _IO + (ADC2, TOUCH),
        14: _IO + (ADC2, TOUCH),
        15: _IO + (ADC2, ),
        16: _IO + (ADC2, ),
        17: _IO + (ADC2,),
        18: _IO + (ADC2,),
        19: _IO + (ADC2, USB),
        20: _IO + (ADC2, USB),
        21: _IO,
        38: _IO + (LED,),  # LED RGB sulla v1.1
        39: _IO ,
        40: _IO ,
        41: _IO ,
        42: _IO ,
        43: _IO + (UART0,),
        44: _IO + (UART0,),
        45: _IO + (STRAPPING,),  # tensione della flash (VDD_SPI)
        46: _IO + (STRAPPING,),  # modalità di boot e messaggi di boot
        47: _IO,
        48: _IO + (LED,),  # LED RGB sulla v1.0
    }


    def valida(self, n, richieste):
        """!
        @brief Verifica che il pin esista e abbia tutte le capacità richieste.
        @details Stampa sulla seriale un avviso per ogni effetto collaterale del pin (strapping,
        USB nativa, UART0) e, se tra le richieste c'è ADC2, l'avviso sul conflitto con il Wi-Fi.
        Gli avvisi non interrompono l'esecuzione. Gli avvisi del pin vengono stampati prima di
        controllare le capacità, quindi possono comparire anche se poi viene sollevata un'eccezione.
        @param n Il numero del pin, che deve essere un intero.
        @param richieste Sequenza (lista o tupla) delle capacità richieste, ad esempio
        (ESP32S3.USCITA, ESP32S3.PWM). Con una sola capacità serve la virgola finale: (ESP32S3.USCITA,).
        Una stringa singola non è valida, perché verrebbe scorsa carattere per carattere.
        @exception TypeError se n non è un intero.
        @exception ValueError se il pin non esiste su questa scheda, se una richiesta non è una
        capacità conosciuta (ad esempio per un errore di battitura) o se il pin non la supporta.
        """
        if not isinstance(n, int):
            raise TypeError ("il numero del pin deve essere un intero")
        if n not in self._PIN:
            raise ValueError(f"Il pin {n} non esiste su questa scheda!")
        if self.STRAPPING in self._PIN[n]:
            print(f"WARNING - Il pin {n} è un pin di strapping: il suo livello all'avvio può influire sul boot.")
        if self.USB in self._PIN[n]:
            print(f"WARNING - Il pin {n} è collegato all'USB nativa: usarlo come GPIO la disattiva.")
        if self.UART0 in self._PIN[n]:
            print(f"WARNING - Il pin {n} è collegato alla UART0: i messaggi di boot della ROM escono qui.")
        for r in richieste:
            if r not in self._CAPACITA:
                raise ValueError(f"La capacità '{r}' non è stata riconosciuta!")
            if r not in self._PIN[n]:
                raise ValueError(f"Il pin {n} non supporta la funzione '{r}'!")
            if r == self.ADC2:
                print(f"WARNING - Il pin {n} non è utilizzabile se stai usando il wifi.")
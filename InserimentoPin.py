"""!
@file InserimentoPin.py
@brief Inserimento non bloccante di un PIN (sequenza di cifre) da un tastierino.
@details
Il modulo definisce la classe InserimentoPin, che compone un tastierino
(ad esempio Keypad4x4) con un buffer di cifre e alcuni tasti di controllo
(conferma, cancella ultima cifra, azzera tutto).

@par Esempio minimo
@code{.py}
from TastierinoNumerico import Keypad4x4
from InserimentoPin import InserimentoPin
import time

kp = Keypad4x4(row_pins=[4, 5, 6, 7], col_pins=[15, 16, 17, 18])
ins = InserimentoPin(kp, min_len=4, max_len=6, timeout_ms=10000)

while True:
    ev = ins.update()
    if ev:
        tipo, valore = ev
        if tipo == InserimentoPin.CIFRA:
            print("*" * len(valore))
        elif tipo == InserimentoPin.CONFERMATO:
            print("PIN:", valore)
        elif tipo == InserimentoPin.RIFIUTATO:
            print("Troppo corto")
    time.sleep_ms(5)
@endcode

@version 1.0
@date    2026
"""

import time


class InserimentoPin:
    """!
    @brief Raccoglie una sequenza di cifre da un tastierino e la conferma con un tasto.

    @details
    La classe non conosce l'hardware: usa qualsiasi oggetto che abbia un metodo
    @c get_key() non bloccante, il quale restituisce il carattere del tasto
    appena premuto oppure @c None (come Keypad4x4).

    Il buffer è una **stringa**, non un intero, così le cifre iniziali a zero
    (es. @c "0042") vengono conservate. Se serve un numero, convertire con
    @c int() dopo la conferma.

    update() restituisce al massimo un evento per chiamata, sotto forma di
    tupla @c (tipo, valore), dove @c tipo è una delle costanti di evento:
     - @c CIFRA      : cifra aggiunta, @c valore = buffer aggiornato;
     - @c CANCELLATO : ultima cifra rimossa, @c valore = buffer aggiornato;
     - @c AZZERATO   : buffer azzerato da tasto o timeout, @c valore = @c "";
     - @c CONFERMATO : sequenza confermata, @c valore = sequenza (il buffer
       interno viene poi azzerato);
     - @c RIFIUTATO  : conferma rifiutata perché troppo corta,
       @c valore = buffer attuale;
     - @c PIENO      : cifra ignorata perché il buffer è pieno,
       @c valore = buffer attuale.

    @note update() va chiamato frequentemente, idealmente ogni 5-10 ms.

    @note Se il tastierino ha l'auto-repeat attivo, tenere premuto un tasto
    inserisce più cifre. Per l'inserimento di un PIN è meglio lasciarlo
    disattivato.

    @warning wait_for_sequence() è bloccante: non usarlo in callback di Timer
    o in task asyncio.
    """

    ## @brief Evento: cifra aggiunta al buffer.
    CIFRA = 'digit'
    ## @brief Evento: ultima cifra cancellata.
    CANCELLATO = 'delete'
    ## @brief Evento: buffer azzerato (tasto di azzeramento o timeout).
    AZZERATO = 'clear'
    ## @brief Evento: sequenza confermata.
    CONFERMATO = 'submit'
    ## @brief Evento: conferma rifiutata (sequenza troppo corta).
    RIFIUTATO = 'rejected'
    ## @brief Evento: cifra ignorata perché il buffer è pieno.
    PIENO = 'full'

    def __init__(self, keypad, confirm='#', delete='*', clear='C',
                 min_len=1, max_len=8, timeout_ms=None):
        """!
        @brief Costruttore: memorizza il tastierino e la configurazione.

        @param keypad     Oggetto con metodo @c get_key() non bloccante
                          (es. un'istanza di Keypad4x4).
        @param confirm    Tasto di conferma della sequenza. Default @c '#'.
        @param delete     Tasto che cancella l'ultima cifra. Default @c '*'.
        @param clear      Tasto che azzera l'intero buffer. Default @c 'C'.
        @param min_len    Numero minimo di cifre per poter confermare (>= 1).
        @param max_len    Numero massimo di cifre nel buffer (>= @p min_len).
        @param timeout_ms Tempo di inattività in ms dopo il quale il buffer
                          viene azzerato. Se @c None il timeout è disattivato.

        @throws ValueError Se le lunghezze non sono valide, se un tasto di
                           controllo è una cifra o se due tasti di controllo
                           coincidono.
        """
        if min_len < 1 or max_len < min_len:
            raise ValueError("Lunghezze non valide: serve 1 <= min_len <= max_len.")
        if confirm == delete or confirm == clear or delete == clear:
            raise ValueError("I tasti di controllo devono essere distinti.")
        for tasto in (confirm, delete, clear):
            if tasto.isdigit():
                raise ValueError("Un tasto di controllo non può essere una cifra.")

        ## @brief Tastierino da cui leggere i tasti.
        self._kp = keypad
        ## @brief Tasto di conferma.
        self._confirm = confirm
        ## @brief Tasto di cancellazione dell'ultima cifra.
        self._delete = delete
        ## @brief Tasto di azzeramento del buffer.
        self._clear = clear
        ## @brief Lunghezza minima per la conferma.
        self._min = min_len
        ## @brief Lunghezza massima del buffer.
        self._max = max_len
        ## @brief Timeout di inattività in ms (None = disattivato).
        self._timeout = timeout_ms
        ## @brief Cifre inserite finora.
        self._buf = ""
        ## @brief Istante (ticks_ms) dell'ultimo tasto premuto.
        self._last_touch = 0

    def get_buffer(self):
        """!
        @brief Restituisce le cifre inserite finora.
        @return Il buffer corrente (str), vuoto se non è stata inserita
                nessuna cifra.
        """
        return self._buf

    def get_length(self):
        """!
        @brief Restituisce il numero di cifre inserite finora.
        @return La lunghezza del buffer (int).
        """
        return len(self._buf)

    def reset(self):
        """!
        @brief Azzera il buffer senza generare eventi.
        @details Utile per ripartire da zero dopo un esito esterno
        (es. PIN errato) o all'apertura di una nuova schermata.
        """
        self._buf = ""

    def update(self):
        """!
        @brief Aggiorna lo stato dell'inserimento (non bloccante).

        @details
        A ogni chiamata controlla prima il timeout di inattività, poi legge un
        eventuale nuovo tasto dal tastierino e lo interpreta:
         - cifra: aggiunta al buffer, se c'è spazio;
         - tasto @c delete: rimuove l'ultima cifra;
         - tasto @c clear: azzera il buffer;
         - tasto @c confirm: conferma la sequenza se lunga almeno @c min_len;
         - qualsiasi altro tasto: ignorato.

        @return Una tupla @c (tipo, valore) oppure @c None se non ci sono
                eventi. Vedere le costanti di evento della classe.
        """
        now = time.ticks_ms()

        # Timeout di inattività: azzera il buffer
        if (self._timeout is not None and self._buf
                and time.ticks_diff(now, self._last_touch) >= self._timeout):
            self._buf = ""
            return (self.AZZERATO, self._buf)

        key = self._kp.get_key()
        if key is None:
            return None
        self._last_touch = now

        if key.isdigit():
            if len(self._buf) >= self._max:
                return (self.PIENO, self._buf)
            self._buf += key
            return (self.CIFRA, self._buf)

        if key == self._delete:
            self._buf = self._buf[:-1]
            return (self.CANCELLATO, self._buf)

        if key == self._clear:
            self._buf = ""
            return (self.AZZERATO, self._buf)

        if key == self._confirm:
            if len(self._buf) < self._min:
                return (self.RIFIUTATO, self._buf)
            seq = self._buf
            self._buf = ""
            return (self.CONFERMATO, seq)

        return None  # tasto non assegnato: ignorato

    def wait_for_sequence(self, poll_ms=5):
        """!
        @brief Attende (in modo bloccante) una sequenza confermata.

        @param poll_ms Intervallo in ms tra due chiamate di update().
                       Default 5 ms.

        @return La sequenza confermata (str).

        @warning Blocca l'esecuzione finché la sequenza non viene confermata.
        Non usarlo in callback di Timer, in task asyncio o dove serve
        reattività: preferire update().
        """
        while True:
            ev = self.update()
            if ev and ev[0] == self.CONFERMATO:
                return ev[1]
            time.sleep_ms(poll_ms)
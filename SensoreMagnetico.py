"""
@file qmc5883l.py
@brief Driver MicroPython per il magnetometro a 3 assi QMC5883L (I2C).
@details Il QMC5883L ha indirizzo I2C 0x0D. Il driver permette di configurare
         il sensore, leggere il campo magnetico (valori grezzi o in Gauss),
         calcolare la direzione (heading) e calibrare offset e scala.

@note Le schede GY-273 possono montare un HMC5883L (indirizzo 0x1E) invece del
      QMC5883L: questo driver NON e' compatibile con l'HMC5883L.

@par Esempio
@code{.py}
from machine import I2C, Pin
from qmc5883l import QMC5883L

i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
qmc = QMC5883L(i2c)
x, y, z = qmc.read()
print(qmc.heading())
@endcode
"""
import struct
import time
from math import atan2, degrees

## @defgroup qmc_modes Modalita' di funzionamento
## @{
## @brief Sensore fermo, nessuna misura.
MODE_STANDBY = 0b00
## @brief Misura continua alla frequenza ODR impostata.
MODE_CONTINUOUS = 0b01
## @}

## @defgroup qmc_odr Output data rate
## @{
## @brief 10 Hz.
ODR_10HZ = 0b00
## @brief 50 Hz.
ODR_50HZ = 0b01
## @brief 100 Hz.
ODR_100HZ = 0b10
## @brief 200 Hz.
ODR_200HZ = 0b11
## @}

## @defgroup qmc_rng Fondo scala
## @{
## @brief +/-2 Gauss (12000 LSB/G).
RNG_2G = 0b00
## @brief +/-8 Gauss (3000 LSB/G).
RNG_8G = 0b01
## @}

## @defgroup qmc_osr Over sampling ratio
## @{
## @brief Oversampling 512.
OSR_512 = 0b00
## @brief Oversampling 256.
OSR_256 = 0b01
## @brief Oversampling 128.
OSR_128 = 0b10
## @brief Oversampling 64.
OSR_64 = 0b11
## @}

## @brief Primo registro dati: X_L, X_H, Y_L, Y_H, Z_L, Z_H.
_REG_DATA = 0x00
## @brief Registro di stato: bit0 DRDY, bit1 OVL, bit2 DOR.
_REG_STATUS = 0x06
## @brief Registro temperatura: TEMP_L, TEMP_H.
_REG_TEMP = 0x07
## @brief Controllo 1: OSR[7:6], RNG[5:4], ODR[3:2], MODE[1:0].
_REG_CTRL1 = 0x09
## @brief Controllo 2: bit7 SOFT_RST, bit6 ROL_PNT, bit0 INT_ENB.
_REG_CTRL2 = 0x0A
## @brief Periodo SET/RESET (valore consigliato 0x01).
_REG_PERIOD = 0x0B
## @brief Chip ID (valore atteso 0xFF).
_REG_CHIP_ID = 0x0D

## @brief Sensibilita' in LSB/Gauss in funzione del fondo scala.
_SENSITIVITY = {RNG_2G: 12000.0, RNG_8G: 3000.0}


class QMC5883L:
    """
    @brief Classe per la gestione del magnetometro QMC5883L.

    @var offset
    Offset (Gauss) sottratto a X, Y, Z dopo la conversione.
    @var scale
    Fattori di scala moltiplicativi per X, Y, Z (soft iron semplificato).
    @var declination
    Declinazione magnetica locale in gradi, sommata all'heading.
    """

    ## @brief Indirizzo I2C di default.
    ADDR = 0x0D

    def __init__(self, i2c, addr=ADDR, mode=MODE_CONTINUOUS, odr=ODR_200HZ,
                 rng=RNG_8G, osr=OSR_512):
        """
        @brief Costruttore: esegue reset e configurazione del sensore.
        @param i2c Istanza di machine.I2C gia' inizializzata.
        @param addr Indirizzo I2C del sensore (default 0x0D).
        @param mode Modalita' di funzionamento (@ref qmc_modes).
        @param odr Output data rate (@ref qmc_odr).
        @param rng Fondo scala (@ref qmc_rng).
        @param osr Over sampling ratio (@ref qmc_osr).
        """
        self.i2c = i2c
        self.addr = addr
        self._rng = rng
        self.offset = [0.0, 0.0, 0.0]
        self.scale = [1.0, 1.0, 1.0]
        self.declination = 0.0
        self.reset()
        self.set_mode(mode, odr, rng, osr)

    # --- accesso ai registri ---
    def _write(self, reg, value):
        """
        @brief Scrive un byte in un registro.
        @param reg Indirizzo del registro.
        @param value Valore da scrivere (0-255).
        """
        self.i2c.writeto_mem(self.addr, reg, bytes([value]))

    def _read(self, reg, n=1):
        """
        @brief Legge n byte a partire da un registro.
        @param reg Indirizzo del primo registro.
        @param n Numero di byte da leggere.
        @return Oggetto bytes con i dati letti.
        """
        return self.i2c.readfrom_mem(self.addr, reg, n)

    # --- configurazione ---
    def reset(self):
        """
        @brief Esegue un soft reset e imposta il periodo SET/RESET.
        @details Dopo il reset attende 10 ms prima di riscrivere i registri.
        """
        self._write(_REG_CTRL2, 0x80)
        time.sleep_ms(10)
        self._write(_REG_PERIOD, 0x01)

    def set_mode(self, mode=MODE_CONTINUOUS, odr=ODR_200HZ, rng=RNG_8G, osr=OSR_512):
        """
        @brief Configura modalita', frequenza, fondo scala e oversampling.
        @param mode Modalita' di funzionamento (@ref qmc_modes).
        @param odr Output data rate (@ref qmc_odr).
        @param rng Fondo scala (@ref qmc_rng).
        @param osr Over sampling ratio (@ref qmc_osr).
        """
        self._rng = rng
        self._write(_REG_CTRL1, (osr << 6) | (rng << 4) | (odr << 2) | mode)

    def chip_id(self):
        """
        @brief Legge il registro Chip ID.
        @return Valore del Chip ID (0xFF per il QMC5883L).
        """
        return self._read(_REG_CHIP_ID)[0]

    # --- lettura ---
    def data_ready(self):
        """
        @brief Indica se e' disponibile un nuovo campione.
        @return True se il bit DRDY e' attivo, altrimenti False.
        """
        return bool(self._read(_REG_STATUS)[0] & 0x01)

    def read_raw(self, timeout_ms=100):
        """
        @brief Legge i valori grezzi dei tre assi.
        @param timeout_ms Tempo massimo di attesa del dato, in millisecondi.
        @return Tupla (x, y, z) di interi con segno a 16 bit.
        @throws OSError Se il dato non e' pronto entro il timeout.
        """
        t0 = time.ticks_ms()
        while not self.data_ready():
            if time.ticks_diff(time.ticks_ms(), t0) > timeout_ms:
                raise OSError("QMC5883L: timeout in attesa del dato")
            time.sleep_ms(1)
        return struct.unpack("<hhh", self._read(_REG_DATA, 6))

    def read(self):
        """
        @brief Legge il campo magnetico in Gauss con la calibrazione applicata.
        @details Calcola (raw / sensibilita' - offset) * scala per ogni asse.
        @return Tupla (x, y, z) in Gauss.
        @throws OSError Se il dato non e' pronto entro il timeout.
        """
        raw = self.read_raw()
        k = _SENSITIVITY[self._rng]
        return tuple(
            (raw[i] / k - self.offset[i]) * self.scale[i] for i in range(3)
        )

    def read_temperature(self):
        """
        @brief Legge la temperatura interna del sensore.
        @note Valore non calibrato (circa 100 LSB/grado C, offset incerto):
              utile solo per misure relative.
        @return Temperatura grezza convertita in gradi (indicativa).
        """
        return struct.unpack("<h", self._read(_REG_TEMP, 2))[0] / 100.0

    def heading(self):
        """
        @brief Calcola la direzione rispetto al nord magnetico.
        @details Valido con il sensore in piano (nessuna compensazione
                 dell'inclinazione). Aggiunge la declinazione impostata.
        @return Direzione in gradi nell'intervallo [0, 360).
        @throws OSError Se il dato non e' pronto entro il timeout.
        """
        x, y, _ = self.read()
        h = degrees(atan2(y, x)) + self.declination
        return h % 360

    # --- calibrazione ---
    def calibrate(self, duration_ms=10000):
        """
        @brief Calibra offset e scala acquisendo minimi e massimi.
        @details Durante la calibrazione il sensore va ruotato lentamente su
                 tutti gli assi. Al termine vengono aggiornati @c offset e
                 @c scale.
        @param duration_ms Durata dell'acquisizione in millisecondi.
        @return Tupla (offset, scale), ciascuno lista di 3 valori.
        @throws OSError Se un campione non e' pronto entro il timeout.
        """
        mn = [1e9] * 3
        mx = [-1e9] * 3
        self.offset, self.scale = [0.0] * 3, [1.0] * 3
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < duration_ms:
            v = self.read()
            for i in range(3):
                mn[i] = min(mn[i], v[i])
                mx[i] = max(mx[i], v[i])
        self.offset = [(mx[i] + mn[i]) / 2 for i in range(3)]
        spans = [(mx[i] - mn[i]) / 2 for i in range(3)]
        avg = sum(spans) / 3
        self.scale = [avg / s if s else 1.0 for s in spans]
        return self.offset, self.scale
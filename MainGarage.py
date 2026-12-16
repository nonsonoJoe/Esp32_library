from Servomotor import Servomotor
from StepMotor import StepMotor
from Led import Led
from SensoreIR import SensoreIR
from SensoreUS import SensoreUS
from TastierinoNumerico import TastierinoNumerico
from LedRGB import LedRGB
from TSL2561 import TSL2561
from Display import Display
from SensoreMagnetico import SensoreMagnetico
import dht
from Button import Button
from machine import I2C,Pin

servo = Servomotor(4)
stepper = StepMotor (5,6,7,8)
semaforo_luce_rossa = Led(9)
semaforo_luce_gialla = Led(10)
semaforo_luce_verda = Led(11)
sensore_ir_in = SensoreIR(1)
sensore_ir_out = SensoreIR(2)
sensore_us_in = SensoreUS(39,40)
sensore_us_out = SensoreUS(41,42)
tastierno = TastierinoNumerico (11, 12, 13, 14, 15, 16, 17, 18)
led_RGB =LedRGB(47,48,38)

#TODO settare uno stato iniziale a questi componenti, se serve
#inizializzazione sensore di luce
SCL = 4
SDA = 5

i2c = I2C(0, scl=Pin(SCL), sda=Pin(SDA))
print("Dispositivi I2C trovati:", i2c.scan())

sensore = TSL2561(i2c)
sensore.integration_time(402)
sensore.gain(1)
sensore.active(True)

#inizializzazione display
display = Display(scl_pin=SCL,sda_pin=SDA)

#dht
sensore_dht = dht.DHT22(Pin(4))

#bottoni
btn_riavvio = Button(0,+1,250)
btn_luce = Button(3,+1,250)

#da settare gli handler



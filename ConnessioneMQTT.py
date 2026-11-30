import network
import time
from umqtt.simple import MQTTClient


class ConnessioneMQTT:
    def __init__(self,
        ssid="test",
        password="12345678",
        mqtt_broker="192.168.137.111",
        client_id="Esp32",
        mqtt_port=1883,
        wifi_timeout=15,
        user=None,
        password_mqtt=None,
        keepalive=60,
    ):
        self.ssid = ssid
        self.password = password
        self.mqtt_broker = mqtt_broker
        self.client_id = client_id
        self.mqtt_port = mqtt_port
        self.wifi_timeout = wifi_timeout
        self.user = user
        self.password_mqtt = password_mqtt
        self.keepalive = keepalive

        self.wlan = network.WLAN(network.STA_IF)
        self.mqtt_client = None
        self._callback = None
        self._topics = []

    def _connetti_wifi(self, force_reset=False):
        if self.wlan.isconnected() and not force_reset:
            return self.wlan.ifconfig()[0]

        if force_reset or not self.wlan.active():
            self.wlan.active(False)
            time.sleep(0.2)
            self.wlan.active(True)
            time.sleep(0.2)

        print(f"Connessione al Wi-Fi '{self.ssid}'...")
        self.wlan.connect(self.ssid, self.password)

        start = time.ticks_ms()
        timeout_ms = self.wifi_timeout * 1000
        while not self.wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), start) > timeout_ms:
                raise RuntimeError(f"Timeout connessione Wi-Fi '{self.ssid}'")
            print(".", end="")
            time.sleep(0.2)

        ip = self.wlan.ifconfig()[0]
        print(f"\nWi-Fi connesso! IP: {ip}")
        return ip

    def connetti(self, force_wifi_reset=False):
        """Connette Wi-Fi e broker MQTT e riapplica callback e sottoscrizioni."""
        self._connetti_wifi(force_reset=force_wifi_reset)

        print(f"Connessione al broker MQTT '{self.mqtt_broker}:{self.mqtt_port}'...")
        self.mqtt_client = MQTTClient(
            self.client_id,
            self.mqtt_broker,
            port=self.mqtt_port,
            user=self.user,
            password=self.password_mqtt,
            keepalive=self.keepalive,
        )

        if self._callback is not None:
            self.mqtt_client.set_callback(self._callback)

        self.mqtt_client.connect()
        print("Broker MQTT connesso!")

        # Ripristina le sottoscrizioni dopo una (ri)connessione
        for topic, qos in self._topics:
            self.mqtt_client.subscribe(topic, qos=qos)

        return self.mqtt_client

    def imposta_callback(self, callback):
        self._callback = callback
        if self.mqtt_client is not None:
            self.mqtt_client.set_callback(callback)

    def sottoscrivi(self, topic, qos=0):
        if isinstance(topic, str):
            topic = topic.encode()
        if (topic, qos) not in self._topics:
            self._topics.append((topic, qos))
        if self.mqtt_client is not None:
            self.mqtt_client.subscribe(topic, qos=qos)

    def pubblica(self, topic, msg, retain=False, qos=0):
        if self.mqtt_client is None:
            raise RuntimeError("Client MQTT non connesso")
        self.mqtt_client.publish(topic, msg, retain=retain, qos=qos)

    def controlla_messaggi(self):
        if self.mqtt_client is None:
            raise RuntimeError("Client MQTT non connesso")
        self.mqtt_client.check_msg()

    def riconnetti_in_loop(self, retry_delay=3):
        """Riprova la connessione finché non riesce (utile nel ciclo principale)."""
        while True:
            try:
                return self.connetti()
            except Exception as e:
                print(f"\nErrore di connessione: {e}. Nuovo tentativo tra {retry_delay}s...")
                time.sleep(retry_delay)
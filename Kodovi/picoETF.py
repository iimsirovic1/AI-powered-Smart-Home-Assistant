
import time
import json
import network
from machine import Pin
from umqtt.simple import MQTTClient


WIFI_SSID  = "Lab220"           
WIFI_SIFRA = "lab220lozinka"     

BROKER     = "195.130.59.221"
PORT       = 1883
KLIJENT_ID = "us2026-kvaka-pico"  

TEMA_DOGADJAJI = b"us2026/kvaka/pico/dogadjaji"  
TEMA_KOMANDA   = b"us2026/kvaka/pico/komanda"    
TEMA_VENTILATOR = b"us2026/kvaka/pico/ventilator"

PIN_T1  = 0    
PIN_T2  = 1    
PIN_LED = 4    

PIN_RELEJ = 5
relej = Pin(PIN_RELEJ, Pin.OUT, value=1)   


t1  = Pin(PIN_T1, Pin.IN, Pin.PULL_UP)
t2  = Pin(PIN_T2, Pin.IN, Pin.PULL_UP)
led = Pin(PIN_LED, Pin.OUT, value=0)


def spoji_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("Spajam se na WiFi:", WIFI_SSID)
        wlan.connect(WIFI_SSID, WIFI_SIFRA)
        while not wlan.isconnected():
            time.sleep(0.5)
            print(".", end="")
    print("\nWiFi OK, IP adresa:", wlan.ifconfig()[0])


def na_poruku(tema, poruka):
    print("Stigla poruka:", tema, poruka)
    try:
        podaci = json.loads(poruka)
    except ValueError:
        print("Poruka nije ispravan JSON - ignorisem.")
        return
    mod = podaci.get("mod")
    if mod == "odsutan":
        led.value(1)
        print("Mod: ODSUTAN -> LED upaljena")
    elif mod == "kod_kuce":
        led.value(0)
        print("Mod: KOD KUCE -> LED ugasena")
    ventilator = podaci.get("ventilator")
    if ventilator == "upali":
        relej.value(0)   
    elif ventilator == "ugasi":
        relej.value(1)   

def spoji_mqtt():
    klijent = MQTTClient(KLIJENT_ID, BROKER, port=PORT, keepalive=60)
    klijent.set_callback(na_poruku)
    klijent.connect()
    klijent.subscribe(TEMA_KOMANDA)
    print("MQTT OK, pretplacen na:", TEMA_KOMANDA)
    klijent.subscribe(TEMA_VENTILATOR)
    print("MQTT OK, pretplacen na:", TEMA_VENTILATOR)
    return klijent

def posalji_dogadjaj(klijent, naziv):
    poruka = json.dumps({"dogadjaj": naziv})
    klijent.publish(TEMA_DOGADJAJI, poruka)
    print("Poslano:", poruka)


def main():
    spoji_wifi()
    klijent = spoji_mqtt()
    staro_t1 = 0
    staro_t2 = 0
    while True:
        try:
            klijent.check_msg()
            novo_t1 = t1.value()
            novo_t2 = t2.value()
            if staro_t1 == 0 and novo_t1 == 1:
                posalji_dogadjaj(klijent, "odlazak")
                time.sleep_ms(300)
            if staro_t2 == 0 and novo_t2 == 1:
                posalji_dogadjaj(klijent, "dolazak")
                time.sleep_ms(300)
            staro_t1 = novo_t1
            staro_t2 = novo_t2
            time.sleep_ms(20)
        except OSError as greska:
            print("Problem s vezom:", greska, "-> ponovo se spajam...")
            time.sleep(2)
            try:
                spoji_wifi()
                klijent = spoji_mqtt()
            except OSError:
                pass

main()

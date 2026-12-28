

import json
import os
import threading

import paho.mqtt.client as mqtt
from mcp.server.fastmcp import FastMCP


MQTT_HOST = os.environ.get("US_MQTT_HOST", "195.130.59.221")
MQTT_PORT = int(os.environ.get("US_MQTT_PORT", "1883"))


KVAKA = "kvaka"


TEMA_TASMOTA   = f"tele/us2026_{KVAKA}_tasmota/SENSOR"   
TEMA_DOGADJAJI = f"us2026/{KVAKA}/pico/dogadjaji"        
TEMA_KOMANDA   = f"us2026/{KVAKA}/pico/komanda"          
TEMA_VENTILATOR = f"us2026/{KVAKA}/pico/ventilator"


mcp = FastMCP("kvaka")


mqtt_client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"mcp-{KVAKA}-{os.getpid()}",
)


brava = threading.Lock()
zadnja_klima = {"temperatura": None, "vlaznost": None}
bafer_dogadjaja = []   


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print(f"[MQTT] Povezan na {MQTT_HOST}:{MQTT_PORT}")
       
        client.subscribe(TEMA_TASMOTA)     
        client.subscribe(TEMA_DOGADJAJI)   
    else:
        print(f"[MQTT] Greska pri povezivanju, kod: {reason_code}")


def on_message(client, userdata, msg):
    global zadnja_klima
    payload = msg.payload.decode("utf-8", errors="replace")
    print(f"[MQTT] {msg.topic} -> {payload}")

    try:
        podaci = json.loads(payload)
    except json.JSONDecodeError:
        return

    
    if msg.topic == TEMA_TASMOTA:
        dht = podaci.get("DHT11", {})
        with brava:
            zadnja_klima = {
                "temperatura": dht.get("Temperature"),
                "vlaznost": dht.get("Humidity"),
            }

    
    elif msg.topic == TEMA_DOGADJAJI:
        dogadjaj = podaci.get("dogadjaj")
        if dogadjaj in ("odlazak", "dolazak"):
            with brava:
                bafer_dogadjaja.append(dogadjaj)


mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message


mqtt_client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
mqtt_client.loop_start()




@mcp.tool()
def procitaj_klimu() -> dict:
    """Procitaj posljednje ocitanje temperature i vlaznosti u sobi.

    Vraca posljednju telemetriju DHT11 senzora sa Tasmota uredjaja:
    temperaturu u stepenima Celzijusa i relativnu vlaznost u procentima.
    Ako uredjaj jos nije objavio podatke, polja su null.
    """
    with brava:
        return dict(zadnja_klima)


@mcp.tool()
def provjeri_dogadjaje() -> dict:
    """Provjeri da li je pritisnut neki taster na picoETF uredjaju.

    Vraca i brise iz bafera najstariji zabiljezeni pritisak tastera:
      - 'odlazak' (taster T1),
      - 'dolazak' (taster T2),
      - null ako od zadnjeg poziva nije bilo novih pritisaka.
    """
    with brava:
        if bafer_dogadjaja:
            return {"dogadjaj": bafer_dogadjaja.pop(0)}
    return {"dogadjaj": None}


@mcp.tool()
def postavi_mod(mod: str) -> dict:
    """Postavi mod sistema i LED indikator na picoETF uredjaju.

    Args:
        mod: 'kod_kuce' (gasi LED) ili 'odsutan' (pali LED).
    """
    if mod not in ("kod_kuce", "odsutan"):
        return {"status": "greska",
                "poruka": "mod mora biti 'kod_kuce' ili 'odsutan'"}
    mqtt_client.publish(TEMA_KOMANDA, json.dumps({"mod": mod}))
    return {"status": "ok", "mod": mod}


@mcp.tool()
def upali_ventilator(stanje: str) -> dict:
    """Upali ili ugasi ventilator spojen preko releja na picoETF uredjaju.

    Args:
        stanje: 'upali' (uključi ventilator) ili 'ugasi' (isključi ventilator).
    """
    if stanje not in ("upali", "ugasi"):
        return {"status": "greska",
                "poruka": "stanje mora biti 'upali' ili 'ugasi'"}
    mqtt_client.publish(TEMA_VENTILATOR, json.dumps({"ventilator": stanje}))
    return {"status": "ok", "ventilator": stanje}



if __name__ == "__main__":
    
    mcp.run()

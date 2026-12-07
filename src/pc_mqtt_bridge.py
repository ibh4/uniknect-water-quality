# PC 端 MQTT 桥接: 从 STM32 串口(COM4)读取光谱数据, 转发到 MQTT Broker
# 手机 APK 订阅同一主题即可收到数据
import json
import time

import paho.mqtt.client as mqtt
import serial

COM_PORT = "COM4"
BAUD = 115200
BROKER = "broker.emqx.io"
PORT = 1883
TOPIC = "uniknect/866224089598048/spectrum"
DEV = "866224089598048"

client = mqtt.Client(client_id="pc-bridge-f413")
client.connect(BROKER, PORT, 30)
client.loop_start()
print("MQTT connected:", BROKER, TOPIC, flush=True)

ser = serial.Serial(COM_PORT, BAUD, timeout=1)
print("Serial open:", COM_PORT, flush=True)

count = 0
while True:
    try:
        raw = ser.readline()
    except Exception as e:
        print("serial error:", e, flush=True)
        time.sleep(1)
        continue
    if not raw:
        continue
    line = raw.decode("utf-8", "ignore").strip()
    if not line.startswith("#SPEC "):
        continue
    try:
        obj = json.loads(line[6:])
    except Exception:
        continue
    payload = {
        "dev": DEV,
        "seq": obj.get("seq"),
        "ts": int(time.time()),
        "v": obj.get("v"),
        "max": obj.get("max"),
    }
    client.publish(TOPIC, json.dumps(payload), qos=0)
    count += 1
    if count % 5 == 1:
        print("published", count, "seq", payload["seq"], "max", payload["max"], flush=True)

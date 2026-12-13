/*
 * EcoSort AI 2.0 - ESP32 Smart Bin Telemetry Node
 * Hardware: ESP32 + HC-SR04 Ultrasonic Sensor + HX711 Load Cell (optional)
 * Transports readings via MQTT (TLS recommended in production).
 */

#include <WiFi.h>
#include <PubSubClient.h>

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST = "192.168.1.100";
const int   MQTT_PORT = 1883;
const int   BIN_ID    = 1;

const int TRIG_PIN = 5;
const int ECHO_PIN = 18;
const float BIN_HEIGHT_CM = 85.0;

WiFiClient espClient;
PubSubClient mqtt(espClient);

float readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  long duration = pulseIn(ECHO_PIN, HIGH, 30000);
  if (duration == 0) return -1.0;
  return duration * 0.0343 / 2.0;
}

void ensureMqtt() {
  while (!mqtt.connected()) {
    mqtt.connect("ecosort-esp32-bin-1");
    delay(1000);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(500);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
}

void loop() {
  if (!mqtt.connected()) ensureMqtt();
  mqtt.loop();

  float dist = readDistanceCm();
  if (dist > 0) {
    float fill = constrain(((BIN_HEIGHT_CM - dist) / BIN_HEIGHT_CM) * 100.0, 0.0, 100.0);
    String payload = "{\"bin_id\":" + String(BIN_ID) +
                     ",\"fill_level_pct\":" + String(fill, 1) +
                     ",\"distance_cm\":" + String(dist, 1) +
                     ",\"source\":\"esp32\"}";
    mqtt.publish("ecosort/v2/bins/readings", payload.c_str());
    Serial.println(payload);
  }
  delay(15000);
}

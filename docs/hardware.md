# Hardware Integration Guide (Mode B)

## Smart Bin Node (ESP32)
- Microcontroller: ESP32 DevKit v1
- Fill sensor: HC-SR04 Ultrasonic (`TRIG=GPIO5`, `ECHO=GPIO18` via voltage divider to 3.3V)
- Optional weight sensor: HX711 + Load Cell
- Firmware: `hardware/esp32/smart_bin_esp32.ino`
- Publishes JSON payloads to MQTT topic `ecosort/v2/bins/readings`.

## Sorting Station (Raspberry Pi)
- Servo gate controlled via `hardware/servo_control/servo_hal.py` (`HARDWARE_MODE_ENABLED=true`).
- Wire a physical normally-closed Emergency Stop switch in series with the motor power rail — software E-stop is a secondary layer, never the sole safety mechanism.

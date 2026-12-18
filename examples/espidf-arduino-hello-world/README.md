# Arduino as an ESP-IDF component

This build regression example uses the existing Arduino 3.3.7 and ESP-IDF 5.5.3 package combination on XIAO ESP32-C3 and XIAO ESP32-S3 Sense. It deliberately stays on the Arduino-compatible package matrix when pure ESP-IDF projects move to 6.1.1.

`app_main()` initializes Arduino and prints the runtime ESP-IDF version every second. Both the ESP-IDF and Arduino example CI jobs discover this project by framework selection.

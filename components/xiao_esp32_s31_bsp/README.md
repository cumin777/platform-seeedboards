# XIAO ESP32-S31 Sense BSP

Board definitions and driver sources were imported from the authoritative XIAO ESP32-S31 test-plan BSP for the 261126 board on December 18, 2026. The source header identifies schematic `261126_final`. The 261019 board is outside this component's scope.

The user LED is active-low on GPIO35. UART0 uses D6 (TX, GPIO58) and D7 (RX, GPIO59). Application code uses the macros in `include/bsp/xiao_esp32_s31.h`.

UART0 builds require no TinyUSB component. Enabling `CONFIG_BSP_CONSOLE_USE_CDC` additionally requires the application's `esp_tinyusb` component, compatible with the 3.x API.

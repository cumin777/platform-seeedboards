#include <stdio.h>
#include <stdlib.h>
#include "bsp/xiao_esp32_s31.h"
#include "driver/uart.h"
#include "seeed_uf2.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static void heartbeat(void *arg)
{
    (void)arg;
    bool on = false;
    for (;;) {
        bsp_led_set(on = !on);
        vTaskDelay(pdMS_TO_TICKS(500));
    }
}

void app_main(void)
{
    ESP_ERROR_CHECK(bsp_led_init());
    if (xTaskCreate(heartbeat, "heartbeat", 2048, NULL, 1, NULL) != pdPASS) {
        abort();
    }
    const uart_config_t cfg = {
        .baud_rate = 115200, .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE, .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE, .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0, &cfg));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_0, BSP_UART0_TX_GPIO, BSP_UART0_RX_GPIO,
                                UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 512, 0, 0, NULL, 0));
    const char ready[] = "\r\nREADY:UF2-UART-1\r\n";
    uart_write_bytes(UART_NUM_0, ready, sizeof(ready) - 1);
    char line[64];
    size_t used = 0;
    bool overflow = false;
    const TickType_t log_period = pdMS_TO_TICKS(1000);
    TickType_t last_log = xTaskGetTickCount() - log_period;
    unsigned long heartbeat_count = 0;
    for (;;) {
        const TickType_t now = xTaskGetTickCount();
        if ((TickType_t)(now - last_log) >= log_period) {
            last_log = now;
            char log[96];
            const int length = snprintf(log, sizeof(log),
                "INFO blink_uart heartbeat=%lu uptime_ms=%lu\r\n",
                ++heartbeat_count, (unsigned long)now * portTICK_PERIOD_MS);
            if (length > 0 && (size_t)length < sizeof(log)) {
                uart_write_bytes(UART_NUM_0, log, (size_t)length);
            }
        }
        unsigned char ch;
        if (uart_read_bytes(UART_NUM_0, &ch, 1, pdMS_TO_TICKS(100)) != 1) {
            continue;
        }
        if (ch == '\r' || ch == '\n') {
            if (!used && !overflow) {
                continue;
            }
            line[used] = 0;
            if (!overflow && seeed_uf2_is_command(line)) {
                const char ack[] = "OK:ENTER-UF2\r\n";
                uart_write_bytes(UART_NUM_0, ack, sizeof(ack) - 1);
                ESP_ERROR_CHECK(uart_wait_tx_done(UART_NUM_0, pdMS_TO_TICKS(500)));
                /* This UART-only app has no active USB stack to detach. */
                ESP_ERROR_CHECK(seeed_uf2_enter(NULL, NULL));
            } else {
                const char error[] = "ERROR:UNKNOWN-COMMAND\r\n";
                uart_write_bytes(UART_NUM_0, error, sizeof(error) - 1);
            }
            used = 0;
            overflow = false;
        } else if (used < sizeof(line) - 1) {
            line[used++] = ch;
        } else {
            overflow = true;
        }
    }
}

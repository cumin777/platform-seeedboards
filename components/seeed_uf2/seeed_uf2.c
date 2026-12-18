#include "seeed_uf2.h"
#include <ctype.h>
#include <string.h>
#include "esp_private/system_internal.h"
#include "esp_rom_sys.h"
#include "esp_system.h"

/* Must match ports/espressif/bootloader_components/main/bootloader_start.c. */
#define APP_REQUEST_UF2_RESET_HINT 0x11F2

bool seeed_uf2_is_command(const char *line)
{
    if (!line) {
        return false;
    }
    while (*line && isspace((unsigned char)*line)) {
        ++line;
    }
    if (strlen(line) < 3 || toupper((unsigned char)line[0]) != 'U' ||
        toupper((unsigned char)line[1]) != 'F' || line[2] != '2') {
        return false;
    }
    line += 3;
    while (*line && isspace((unsigned char)*line)) {
        ++line;
    }
    return *line == '\0';
}

esp_err_t seeed_uf2_enter(seeed_uf2_prepare_fn prepare, void *context)
{
    if (prepare) {
        esp_err_t err = prepare(context);
        if (err != ESP_OK) {
            return err;
        }
    }
    /* Keep the reset reason object linked, following TinyUF2's runtime app. */
    (void)esp_reset_reason();
    esp_reset_reason_set_hint((esp_reset_reason_t)APP_REQUEST_UF2_RESET_HINT);
    esp_rom_delay_us(20000);
    esp_restart();
    return ESP_FAIL;
}

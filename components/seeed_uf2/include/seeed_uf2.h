#pragma once
#include <stdbool.h>
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif

/* Called on the application task before the reset hint is written.
 * An application that owns TinyUSB must disconnect it here. */
typedef esp_err_t (*seeed_uf2_prepare_fn)(void *context);

bool seeed_uf2_is_command(const char *line);
/* Does not return on success. Call from a task, after draining the UART ACK. */
esp_err_t seeed_uf2_enter(seeed_uf2_prepare_fn prepare, void *context);

#ifdef __cplusplus
}
#endif

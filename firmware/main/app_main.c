#include "app.h"
#include "esp_log.h"
#include "pi_core/pi_core.h"

static const char *TAG = "paraintercom";

void app_main(void)
{
    ESP_LOGI(TAG, "paraIntercom firmware %s", PI_CORE_VERSION);
    app_run();
}

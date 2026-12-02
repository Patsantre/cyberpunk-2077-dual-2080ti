#pragma once
#include <stdlib.h>

static inline const char *render_pci(void) {
    const char *value = getenv("CAPTURE_RENDER_PCI");
    return value && *value ? value : "0000:03:00.0";
}

static inline const char *second_pci(void) {
    const char *value = getenv("CAPTURE_SECOND_PCI");
    return value && *value ? value : "0000:04:00.0";
}

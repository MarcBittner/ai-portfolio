#include "protocol.h"

double depth_filter(double previous, double reading) {
    return previous + 0.2 * (reading - previous);
}

int frame_ok(uint8_t version) {
    return version == FRAME_VERSION;
}

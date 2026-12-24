// Leak shut-off valve, firmware 1.9.
#pragma once

#define REPORT_INTERVAL_S        60    // flow and pressure
#define REPORT_ON_CLOCK          0     // offset taken from the serial number
#define UPLOAD_MAX_READINGS      20
#define OFFLINE_BUFFER_READINGS  720   // flash, 12 hours

#define RETRY_BASE_S             2
#define RETRY_MAX_S              120
#define RETRY_JITTER             1

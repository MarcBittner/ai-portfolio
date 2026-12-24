// Cold-room probe, firmware 2.4. Shared by all probe models.
#pragma once

#define REPORT_INTERVAL_S        30    // one temperature reading
#define REPORT_ON_CLOCK          1     // 1: every probe sends at :00 and :30
#define UPLOAD_MAX_READINGS      1     // readings in one HTTPS request
#define OFFLINE_BUFFER_READINGS  60    // RAM ring buffer, oldest is overwritten

#define RETRY_BASE_S             5     // doubles after each failure
#define RETRY_MAX_S              60
#define RETRY_JITTER             0     // 1: wait a random part of the delay

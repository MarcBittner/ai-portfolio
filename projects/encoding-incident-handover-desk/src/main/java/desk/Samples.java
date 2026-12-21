package desk;

import java.util.List;

final class Samples {
    private Samples() {}

    static final List<Incident> SHIFT = List.of(
        new Incident("INC-2041", "Northfield Sports Network", "enterprise", "live", "HEVC", "HEVC_ENCODER_CRASH",
            "Live event encoder exited with SIGSEGV during 10-bit HDR HEVC two-pass ladder; stream restarted twice", 38, true, "open"),
        new Incident("INC-2042", "Harbor Studios", "enterprise", "vod", "AV1", "AV1_PIXFMT_UNSUPPORTED",
            "Job failed: pixel format yuv422p10le is not supported by the AV1 preset", 95, false, "open"),
        new Incident("INC-2043", "Pinewood Streaming", "growth", "vod", "H.264", "S3_ACCESS_DENIED",
            "Output upload failed with HTTP 403 AccessDenied on s3://pinewood-out/vod/", 140, false, "waiting-customer"),
        new Incident("INC-2044", "Lumen Kids TV", "growth", "vod", "H.264", "INPUT_NO_MOOV",
            "Input analysis failed: moov atom not found in episode_114.mp4", 22, false, "open"),
        new Incident("INC-2045", "Cobalt News Live", "enterprise", "live", "H.264", "LIVE_TS_DISCONTINUITY",
            "RTMP ingest shows repeated timestamp discontinuities, output stalls every ~90 seconds", 12, true, "open"),
        new Incident("INC-2046", "Brightline Archive", "starter", "vod", "H.264", "QUEUE_STALL",
            "Jobs queued for 41 minutes, none started; 6 concurrent encodes already running", 41, false, "open"),
        new Incident("INC-2047", "Harbor Studios", "enterprise", "vod", "AV1", "AV1_PIXFMT_UNSUPPORTED",
            "Job failed: pixel format yuv422p10le is not supported by the AV1 preset (second title, same ladder)", 30, false, "open"),
        new Incident("INC-2048", "Riverbend Media", "growth", "vod", "HEVC", "AV1_PIXFMT_UNSUPPORTED",
            "Job failed: pixel format yuv422p10le is not supported by the AV1 preset", 300, false, "resolved"),
        new Incident("INC-2049", "Pinewood Streaming", "growth", "vod", "H.264", "MANIFEST_BASE_URL_MISMATCH",
            "DASH manifest points at an origin host that does not serve the segments", 18, false, "open"));
}

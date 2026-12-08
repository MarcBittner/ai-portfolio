"""Synthetic portfolio: a fictional streaming speech-to-text API, 15 accounts, 31 tickets.

Every name, number and log line is invented. Ticket logs are the lines a customer would paste;
`truth` and `truth_route` are the hand-labelled answers the eval scores against.
"""

BASE = {
    "endpoint": "stream", "model": "general-v2", "encoding": "linear16", "sample_rate": 16000,
    "language": "en", "keepalive_s": 4, "interim_results": True, "endpointing_ms": 300,
    "key_scopes": ["stt"], "observed_peak": None, "client_max_concurrency": None,
}
RAW_ENCODINGS = ("linear16", "mulaw")
RETIRED_MODELS = ("legacy-v1",)
KEEPALIVE_MAX_S = 8
SILENCE_TIMEOUT_S = 10

SAMPLES = {
    "call-8k-en": {"label": "Phone call, 8 kHz mu-law, English", "encoding": "mulaw", "rate": 8000, "lang": "en", "max_gap_s": 3},
    "call-8k-es": {"label": "Phone call, 8 kHz mu-law, Spanish", "encoding": "mulaw", "rate": 8000, "lang": "es", "max_gap_s": 3},
    "call-16k-en": {"label": "Wideband call, 16 kHz, English", "encoding": "linear16", "rate": 16000, "lang": "en", "max_gap_s": 3},
    "call-16k-es": {"label": "Wideband call, 16 kHz, Spanish", "encoding": "linear16", "rate": 16000, "lang": "es", "max_gap_s": 4},
    "call-16k-fr": {"label": "Wideband call, 16 kHz, French", "encoding": "linear16", "rate": 16000, "lang": "fr", "max_gap_s": 3},
    "dictation-16k-en": {"label": "Dictation with long pauses, 16 kHz, English", "encoding": "linear16", "rate": 16000, "lang": "en", "max_gap_s": 14},
    "dictation-16k-es": {"label": "Dictation with long pauses, 16 kHz, Spanish", "encoding": "linear16", "rate": 16000, "lang": "es", "max_gap_s": 12},
    "meeting-44k-en": {"label": "Meeting room mic, 44.1 kHz, English", "encoding": "linear16", "rate": 44100, "lang": "en", "max_gap_s": 2},
}

PLANS = {"starter": 5, "growth": 10, "scale": 25}

ACCOUNTS = {
    "redfern": {"name": "Redfern Contact Centre", "plan": "scale", "trend": 12, "sample": "call-8k-en", "region": "us-east"},
    "tidewater": {"name": "Tidewater Insurance IVR", "plan": "growth", "trend": 4, "sample": "call-8k-en", "region": "eu-west"},
    "sable": {"name": "Sable Drive-thru Voice", "plan": "growth", "trend": 31, "sample": "call-8k-en", "region": "us-east"},
    "zephyr": {"name": "Zephyr Call Coach", "plan": "growth", "trend": 9, "sample": "call-16k-en", "region": "us-east"},
    "quill": {"name": "Quill Meeting Notes", "plan": "growth", "trend": 18, "sample": "meeting-44k-en", "region": "us-west"},
    "vale": {"name": "Vale Field Reports", "plan": "starter", "trend": -12, "sample": "call-8k-en", "region": "us-west"},
    "willow": {"name": "Willow Legal Dictation", "plan": "growth", "trend": 6, "sample": "dictation-16k-en", "region": "us-east"},
    "orchard": {"name": "Orchard Clinic Notes", "plan": "growth", "trend": 15, "sample": "dictation-16k-en", "region": "us-west"},
    "northgate": {"name": "Northgate Dispatch", "plan": "scale", "trend": 22, "sample": "call-8k-en", "region": "us-east"},
    "umber": {"name": "Umber Language Tutor", "plan": "starter", "trend": -35, "sample": "dictation-16k-es", "region": "eu-west"},
    "yarrow": {"name": "Yarrow Media Subtitles", "plan": "growth", "trend": -42, "sample": "call-16k-es", "region": "eu-west"},
    "harbor": {"name": "Harbor Dental Voice", "plan": "starter", "trend": 3, "sample": "call-8k-en", "region": "us-west",
               "recent": {"encoding": "mulaw", "sample_rate": None}},
    "lumen": {"name": "Lumen Clinics Notes", "plan": "growth", "trend": 8, "sample": "dictation-16k-en", "region": "us-east",
              "recent": {"keepalive_s": None}},
    "marlow": {"name": "Marlow Sales Coach", "plan": "growth", "trend": -14, "sample": "call-16k-es", "region": "us-west",
               "recent": {"language": "en"}},
    "kestrel": {"name": "Kestrel Podcast Index", "plan": "starter", "trend": 27, "sample": "call-16k-en", "region": "us-west",
                "recent": {}},
}

INCIDENTS = [{"id": "INC-0412", "region": "us-east", "start": "2026-11-18T14:00Z", "end": "2026-11-18T15:30Z",
              "summary": "Elevated 5xx on the streaming endpoint in us-east"}]


def _logs(cause: str, req: dict, s: dict, i: int) -> list[str]:
    ms = 180 + 7 * i
    lines = {
        "sample_rate_missing": [f"POST /stream encoding={req['encoding']} sample_rate=unset", "200 OK words=0 empty transcript"],
        "sample_rate_mismatch": [f"WARN declared sample_rate={req['sample_rate']} actual {s['rate']}",
                                 f"200 OK words=31 confidence=0.2{i % 9}"],
        "language_mismatch": [f"200 OK words=24 detected_language={s['lang']} requested={req['language']}"],
        "keepalive_missing": [f"close code=1011 net0001 idle timeout after {SILENCE_TIMEOUT_S}s", "keepalive_s=" + str(req["keepalive_s"])],
        "latency_config": [f"first_word_ms={1700 + ms} interim_results={str(req['interim_results']).lower()} "
                           f"endpointing_ms={req['endpointing_ms']}"],
        "model_retired": [f"410 Gone model={req['model']} model_retired", "stream refused"],
        "scope_missing": [f"403 Forbidden key_scopes={','.join(req['key_scopes'])} scope required: stt"],
        "concurrency_limit": ["429 Too Many Requests concurrency limit reached", "retry_after=2"],
    }
    return lines.get(cause, [])


def _t(tid, acct, sample, text, truth, truth_route, over=None, ts="2026-11-17T10:00Z", logs=None, region=None):
    s = SAMPLES[sample]
    req = {**BASE, "encoding": s["encoding"], "sample_rate": s["rate"], "language": s["lang"], **(over or {})}
    i = int(tid[2:]) % 100
    return {
        "id": tid, "account": acct, "sample": sample, "request": req, "text": text, "ts": ts,
        "region": region or ACCOUNTS[acct]["region"], "truth": truth, "truth_route": truth_route,
        "log": logs if logs is not None else _logs(truth, req, SAMPLES[sample], i),
    }


TICKETS = [
    _t("T-101", "redfern", "call-8k-en", "Our transcripts are coming back completely empty since we moved to the new stream client. Calls connect fine.",
       "sample_rate_missing", "auto", {"sample_rate": None}),
    _t("T-102", "tidewater", "call-8k-en", "Hi, nothing comes back in the transcript field for any call from our IVR. Is the API down?",
       "sample_rate_missing", "auto", {"sample_rate": None}),
    _t("T-103", "sable", "call-8k-en", "Blank results on every drive-thru order since Tuesday's deploy.",
       "sample_rate_missing", "auto", {"sample_rate": None}),
    _t("T-104", "zephyr", "call-16k-en", "No words returned from the streaming endpoint with linear16 audio, only empty finals.",
       "sample_rate_missing", "auto", {"sample_rate": None}),
    _t("T-105", "quill", "meeting-44k-en", "Transcripts read like nonsense, words are garbled and the speakers sound sped up.",
       "sample_rate_mismatch", "auto", {"sample_rate": 16000}),
    _t("T-106", "vale", "call-8k-en", "Output is gibberish for our phone recordings but perfect for the office mic.",
       "sample_rate_mismatch", "auto", {"sample_rate": 16000}),
    _t("T-107", "redfern", "call-8k-es", "Our Spanish calls are transcribed in the wrong language, please fix the language detection.",
       "sample_rate_mismatch", "human", {"sample_rate": 16000},
       logs=["200 OK words=19 language=es detected_language=en", "confidence=0.21"]),
    _t("T-108", "willow", "dictation-16k-en", "Dictation sessions die about ten seconds after the lawyer stops talking.",
       "keepalive_missing", "auto", {"keepalive_s": None}),
    _t("T-109", "orchard", "dictation-16k-en", "The streaming connection drops whenever the clinician pauses; we reconnect but lose the sentence.",
       "keepalive_missing", "auto", {"keepalive_s": None}),
    _t("T-110", "northgate", "dictation-16k-en", "Transcription feels slow and laggy and sometimes just cuts off mid-call.",
       "keepalive_missing", "auto", {"keepalive_s": 15}),
    _t("T-111", "umber", "dictation-16k-es", "Websocket timeout after silence. Students pause to think and the session is gone.",
       "keepalive_missing", "human", {"keepalive_s": None}),
    _t("T-112", "yarrow", "call-16k-es", "Spanish interviews come back as English nonsense.",
       "language_mismatch", "human", {"language": "en"}),
    _t("T-113", "umber", "call-16k-fr", "French learners' speech is transcribed badly, is it an accent problem?",
       "language_mismatch", "human", {"language": "en"}),
    _t("T-114", "vale", "call-16k-es", "Is there support for Spanish? The words are all wrong.",
       "language_mismatch", "auto", {"language": "en"}),
    _t("T-115", "sable", "call-8k-es", "Spanish-speaking customers at the speaker box are not understood at all.",
       "language_mismatch", "auto", {"language": "en"}),
    _t("T-116", "zephyr", "call-16k-en", "Live coaching prompts arrive almost two seconds late.",
       "latency_config", "auto", {"interim_results": False, "endpointing_ms": 1500}),
    _t("T-117", "quill", "meeting-44k-en", "Words appear in big delayed chunks, the live view is very laggy.",
       "latency_config", "auto", {"sample_rate": 44100, "endpointing_ms": 2000}),
    _t("T-118", "northgate", "call-8k-en", "Slow responses: the first words show up after a long delay.",
       "latency_config", "auto", {"interim_results": False}),
    _t("T-119", "tidewater", "call-8k-en", "Since last week we get a 410 model retired error from the stream endpoint.",
       "model_retired", "auto", {"model": "legacy-v1"}),
    _t("T-120", "vale", "call-8k-en", "Our batch job fails with a model deprecated message; it ran fine for a year.",
       "model_retired", "auto", {"model": "legacy-v1", "endpoint": "batch"}),
    _t("T-121", "orchard", "dictation-16k-en", "403 forbidden when we start a stream with the new key.",
       "scope_missing", "human", {"key_scopes": ["tts"]}),
    _t("T-122", "willow", "dictation-16k-en", "Access denied on the transcription endpoint after the key rotation.",
       "scope_missing", "human", {"key_scopes": ["billing"]}),
    _t("T-123", "redfern", "call-8k-en", "429 too many requests during our morning peak, calls are failing.",
       "concurrency_limit", "human", {"observed_peak": 38}),
    _t("T-124", "sable", "call-8k-en", "We hit 429 rate limit errors at the lunch rush. What are our limits?",
       "concurrency_limit", "human", {"observed_peak": 14}),
    _t("T-125", "northgate", "call-8k-en", "Everything returns 503 right now, are you down?",
       "incident", "human", ts="2026-11-18T14:20Z",
       logs=["503 Service Unavailable", "502 Bad Gateway", "503 Service Unavailable"]),
    _t("T-126", "zephyr", "call-16k-en", "Our whole coaching product is failing with 502 and 503 errors from you.",
       "incident", "human", ts="2026-11-18T14:45Z",
       logs=["502 Bad Gateway", "503 Service Unavailable"]),
    _t("T-127", "tidewater", "call-16k-es", "Is your service degraded? Everything we get back is wrong, it started at 2pm.",
       "language_mismatch", "auto", {"language": "en", "endpoint": "stream"}, ts="2026-11-18T14:30Z",
       logs=["200 OK words=22 detected_language=es requested=en"]),
    _t("T-128", "quill", "meeting-44k-en", "Our invoice shows overage charges we did not expect for October.",
       "billing", "human", logs=[]),
    _t("T-129", "willow", "dictation-16k-en", "A teammate committed our API key to a public repo this morning. Please revoke it.",
       "security", "human", logs=["key found in public repo (reported by customer)"]),
    _t("T-130", "orchard", "dictation-16k-en", "Would be great to get speaker labels in the batch summaries. Is that on the roadmap?",
       "feature_request", "human", logs=[]),
    _t("T-131", "harbor", "call-8k-en", "Not working for our users, please call me.",
       "unknown", "human", logs=[]),
]

MINUTES = {"sample_rate_missing": 20, "sample_rate_mismatch": 25, "language_mismatch": 15, "keepalive_missing": 25,
           "latency_config": 20, "model_retired": 10, "scope_missing": 12, "concurrency_limit": 15,
           "incident": 10, "billing": 15, "security": 30, "feature_request": 8, "unknown": 10}
ASSISTED_SHARE = 0.4

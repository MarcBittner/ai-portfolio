JD stack: distributed cloud-native services and APIs, containers, queuing and retries, non-API sources (EDI, flat files, documents), model serving, RPA-style automation
Demo stack: Python 3.11, FastAPI, container image, in-memory queue with retries and dead letters, three source parsers, batched model stand-in with circuit breaker
JD problem: production AI for prior authorization and claims work that must be fault tolerant, idempotent, fed by legacy systems and watched for degradation
Demo addresses: a request from EDI, fixed-width or fax input is queued once, scored within a latency budget, approved or handed to a nurse, written once, with alerts for outage, dead letters and a changed form

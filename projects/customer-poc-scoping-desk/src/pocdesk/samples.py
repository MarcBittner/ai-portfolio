SAMPLES = [
    {
        "id": "radar-port",
        "title": "1. Radar signal chain, MATLAB prototype to embedded GPU",
        "text": (
            "Call with the program's chief engineer and two algorithm leads. Their radar signal chain exists as a MATLAB prototype "
            "plus a hand-tuned C library on an old DSP board. The mission is to fly an upgraded sensor on a Jetson-class embedded GPU "
            "by next year's flight test. The network is air-gapped, so no hosted services at all. The chief engineer said results "
            "must be bit-exact against the MATLAB reference or within a documented 1e-6 tolerance, and the program office will want "
            "DO-178C style verification evidence before anything flies. Latency is a hard real-time limit of 5 ms per frame. "
            "They need a working demonstration in 10 weeks for the program review, and they prefer the lowest schedule risk over "
            "the highest speedup. Target is a 6x speedup over the DSP. Two of their engineers can support the effort."
        ),
    },
    {
        "id": "legacy-ada",
        "title": "2. Ada flight-control routines to a modern language",
        "text": (
            "Intro call with a prime contractor's software lead. The legacy flight-control routines are written in Ada 95 and "
            "must move to a memory-safe language on ARM Cortex hardware. Everything runs on-prem inside a classified enclave. "
            "Certification is mandatory: any change needs traceable proof that behaviour is unchanged, and MISRA compliance is a "
            "must. They care most about cost and about proof that the new code is equivalent. The timeline is 16 weeks to a "
            "first demo. Nobody has decided yet how many routines are in scope."
        ),
    },
    {
        "id": "thin-notes",
        "title": "3. Thin notes from a first meeting",
        "text": (
            "Met an engineering director at a conference. They have a lot of old numerical code and want it faster. "
            "They liked the idea of automated verification and asked for a quote. Follow up next month."
        ),
    },
]

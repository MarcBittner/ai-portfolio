SAMPLES = [
    {
        "id": "radar-edge",
        "title": "Airborne radar chain in MATLAB",
        "notes": ("The program office runs a pulse-compression and detection chain in MATLAB on a ground workstation and wants it on the aircraft. "
                  "The deployment is air-gapped. The pod must finish each frame in under 8 ms and stay under 30 W. "
                  "The demo to the program office sponsor is in 10 weeks. Outputs must be traceable to the MATLAB reference "
                  "and the flight software will go through DO-178C review. Unit cost is a secondary concern, about $6k."),
    },
    {
        "id": "vision-factory",
        "title": "Factory inspection in Python",
        "notes": ("A plant runs a defect-detection pipeline in Python on a rack server and wants it next to the line camera. "
                  "Each image must be processed within 40 ms and the box has a 15 W budget. The plant manager approves the purchase and "
                  "wants a working demo in 8 weeks. The network to the plant is reliable but unit cost must stay under $5k."),
    },
    {
        "id": "thin-notes",
        "title": "A first call with little said",
        "notes": "They have some legacy signal code and want it faster on new hardware, and are open to ideas.",
    },
]

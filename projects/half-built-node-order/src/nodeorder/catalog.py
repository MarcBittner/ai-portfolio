"""What can be ordered, what can break, and what each step is called. Every figure here is made up."""

NETWORKS = {"amber": ("Amber chain", 900), "birch": ("Birch chain", 1400),
            "cedar": ("Cedar chain", 600)}
# size: label, made-up price in US dollars a month
SIZES = {"small": ("Small", 90), "medium": ("Medium", 180), "large": ("Large", 360)}
FAULTS = {
    "answer": "Node starts, its answer is lost",
    "disk": "Making the disk fails",
    "start": "Starting the node fails",
    "none": "Nothing breaks",
}
STEPS = [("reserve", "Reserve a machine"), ("disk", "Make the disk"), ("start", "Start the node"),
         ("catchup", "Catch up with the chain"), ("check", "Check the node"), ("address", "Give out the address")]
# Seconds each step's work takes in this demo.
STEP_SECONDS = {"reserve": 0.4, "disk": 0.9, "start": 0.9, "catchup": 1.5, "check": 0.4, "address": 0.3}
TRIES = 3

"""Synthetic pages for a report-impression service: HL7 in, GPU model on Kubernetes, HL7 result back."""
from dataclasses import dataclass

HOPS = ["hl7-listener", "hl7-parser", "study-queue", "impression-model", "result-sender"]
BASELINE_MS = {"hl7-listener": 40, "hl7-parser": 60, "study-queue": 300, "impression-model": 4200, "result-sender": 250}
SLO_SECONDS = 20
SLO_TARGET = 0.99

NORMAL = {
    "gpu_pods_pending": 0, "gpu_nodes_ready": 6, "node_change": False,
    "model_release": False, "oom_restarts": 0,
    "parse_error_rate": 0.001, "sites_with_errors": 0, "interface_change": False,
    "ack_timeout_rate": 0.002, "retry_backlog": 3,
}


@dataclass(frozen=True)
class Incident:
    id: str
    title: str
    page: str
    team: str
    spans: dict
    signals: dict
    events: tuple
    delayed_studies: int
    minutes: int
    truth: str


def _spans(**over):
    return {**BASELINE_MS, **{k.replace("_", "-"): v for k, v in over.items()}}


INCIDENTS = [
    Incident(
        "INC-1", "Impressions are minutes late", "Report SLO burning 22x: p95 time to impression 190 s (target 20 s)",
        "platform", _spans(study_queue=184000, impression_model=4400),
        {**NORMAL, "gpu_pods_pending": 4, "gpu_nodes_ready": 2, "node_change": True},
        (("02:04", "Node group upgrade started on the GPU pool (new AMI)"),
         ("02:07", "4 of 6 GPU nodes drained; replacements fail to join: driver version mismatch"),
         ("02:11", "4 impression-model pods Pending: no node with a free GPU"),
         ("02:16", "Page: report SLO burn rate above 14x on both windows")),
        412, 31, "capacity_lost",
    ),
    Incident(
        "INC-2", "Impression requests time out after a release", "Report SLO burning 31x: 1 in 3 impression calls time out",
        "ml-serving", _spans(impression_model=48000, study_queue=2100),
        {**NORMAL, "model_release": True, "oom_restarts": 14},
        (("14:30", "Release impression-model 2026.12.1 rolled out (larger context window)"),
         ("14:34", "First pod restarted: CUDA out of memory"),
         ("14:41", "14 restarts across 6 pods"),
         ("14:42", "Page: report SLO burn rate above 14x on both windows")),
        268, 19, "bad_release",
    ),
    Incident(
        "INC-3", "One hospital's reports stop arriving", "HL7 negative acknowledgements from one sending site",
        "integrations", _spans(hl7_parser=75),
        {**NORMAL, "parse_error_rate": 0.18, "sites_with_errors": 1, "interface_change": True},
        (("07:00", "Site B announced an interface engine upgrade for this morning"),
         ("07:12", "Parser rejects messages from site B: unknown character set in MSH-18"),
         ("07:13", "Messages from the other 11 sites parse normally"),
         ("07:20", "Page: HL7 negative acknowledgement rate above 5% for one site")),
        96, 44, "interface_change",
    ),
    Incident(
        "INC-4", "Impressions are generated but not delivered", "Report SLO burning 17x: results not acknowledged by the hospital system",
        "integrations", _spans(result_sender=62000),
        {**NORMAL, "ack_timeout_rate": 0.41, "retry_backlog": 530},
        (("10:02", "Receiving report system at site D starts answering slowly"),
         ("10:05", "Result sender acknowledgement timeouts reach 41%"),
         ("10:09", "Retry backlog passes 500 messages"),
         ("10:10", "Page: report SLO burn rate above 14x on both windows")),
        187, 26, "downstream_slow",
    ),
    Incident(
        "INC-5", "A short latency blip", "p95 time to impression 26 s for six minutes",
        "platform", _spans(impression_model=6900, study_queue=900),
        {**NORMAL, "gpu_pods_pending": 1},
        (("19:40", "p95 time to impression rises to 26 s"),
         ("19:43", "One impression-model pod Pending for 90 s, then scheduled"),
         ("19:46", "Latency back to normal with no action")),
        7, 6, "unproven",
    ),
]
BY_ID = {i.id: i for i in INCIDENTS}

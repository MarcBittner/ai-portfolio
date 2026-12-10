"""Flaw rules for a storage-feature design doc. Code decides; the model only suggests extras."""

from __future__ import annotations

from dataclasses import dataclass

WEIGHT = {"critical": 10, "high": 6, "medium": 3}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    boundary: str
    surface: str
    control: str
    weak: str
    fix: str
    question: str


# surface: the design has this attack surface. control: a sentence that closes it.
# weak: a sentence that says outright it is open.
RULES: list[Rule] = [
    Rule("READ-VERIFY", "Reads are not checked against the content commitment", "critical",
         "storage node / cache -> reader",
         r"\b(readers?|on read|downloads?|fetch(es)?|serves?|retriev\w+)\b",
         r"(verif\w+|check\w*|recomput\w+|compar\w+)[^.]*\b(hash|commitment|merkle|proof|digest|blob id)\b",
         r"trusts? the (node|cache|aggregator|gateway|server|response)|returns? (the )?(bytes|data|response) (as is|as-is|directly)",
         "The reader recomputes the content commitment from what it received and rejects a mismatch.",
         "If one node returns altered bytes, which component notices?"),
    Rule("WRITE-AUTH", "Writes are accepted without an authenticated caller", "critical",
         "client -> upload service",
         r"\b(uploads?|writes?|stores?|put)\b",
         r"(sign(ed|s|ature)|authenticat\w+|mtls|api key|capability token)",
         r"\b(anyone can (upload|write|store)|anonymous (upload|write)s?|open endpoint|no auth\w*|unauthenticated)",
         "Require a signed request tied to an account, and check it on the storage node, not only at the front door.",
         "Who can write, and which component refuses everyone else?"),
    Rule("QUOTA", "No limit on size, rate or paid capacity before bytes are accepted", "high",
         "client -> upload service",
         r"\b(uploads?|writes?|accepts?|put)\b",
         r"(size (limit|cap)|max(imum)? (size|blob)|rate[- ]limit\w*|quota|pa(id|yment|ys) (for )?(storage|capacity|before|first)|reserved (storage|capacity))",
         r"\b(unlimited|no (size )?(limit|cap|quota)|any size)\b",
         "Check size, rate and prepaid capacity before reading the body.",
         "What does it cost an attacker to fill a node's disk?"),
    Rule("ACK-QUORUM", "A write is called durable before enough nodes hold it", "high",
         "upload service -> storage nodes",
         r"\b(uploads?|writes?|stores?|sends?|go(es)? to|saved?)\b.*\b(shards?|slivers?|replicas?|storage nodes|fragments?)\b"
         r"|\b(shards?|slivers?|replicas?|storage nodes|fragments?)\b.*\b(success|acknowledg\w+|certif\w+|saved)\b",
         r"(quorum|two[- ]thirds|2/3|2f ?\+ ?1|majority)",
         r"(first|single|one) (node )?(ack\w*|response|confirmation)|as soon as (any|one)|fire[- ]and[- ]forget",
         "Certify a write only after signed acknowledgements from a quorum sized for the faulty-node bound.",
         "How many nodes can lie or vanish right after the client sees success?"),
    Rule("REPLAY", "Signed requests can be replayed", "high",
         "network -> storage node",
         r"\bsign(ed|s|ature|atures)\b",
         r"(nonce|expir\w+|epoch (number )?(in|inside) the sign\w+|sign\w+[^.]*\b(epoch|timestamp|sequence)|idempotency)",
         r"(never expires?|no (nonce|expiry)|reusable (signature|token)|long[- ]lived (signature|token))",
         "Put an expiry or epoch and a nonce inside the signed bytes.",
         "What happens if yesterday's signed request is sent again today?"),
    Rule("DELETE-AUTH", "Deletion is not bound to the owner", "high",
         "client -> storage node",
         r"\b(delet\w+|remov\w+ (a |the )?blobs?|garbage[- ]collect\w*)",
         r"(only the owner|owner('s)? (signature|signed|key)|signed by the owner|ownership (is )?(check\w+|verif\w+)|on[- ]chain owner)",
         r"(anyone (with|who knows) the (id|blob id|link|url) can delete|delet\w+[^.]{0,30}\bby id\b|without (an )?owner)",
         "A delete needs the owner's signature, checked against the ownership record.",
         "Can someone who only knows a blob id delete it?"),
    Rule("CONFIDENTIAL", "Private data reaches nodes in the clear", "critical",
         "client -> third-party storage",
         r"\b(private|confidential|personal|sensitive|medical|secret documents?)\b",
         r"(client[- ]side encrypt\w+|encrypt\w+ (on the client|before (upload\w*|leaving|it is sent)))",
         r"(plaintext|unencrypted|in the clear|encrypt\w* (on|at) the server)",
         "Encrypt on the client before encoding; nodes only ever hold ciphertext.",
         "If a node operator reads their own disk, what do they learn?"),
    Rule("MEMBERSHIP", "Node membership changes without a verified handoff", "high",
         "old committee -> new committee",
         r"\b(committee|membership|new nodes?|join(s|ing)?|epoch change|rebalanc\w+)\b",
         r"(old (committee|nodes)[^.]*sign|signed (handoff|committee|membership)|on[- ]chain (committee|membership|registry)|confirm\w* (receipt|possession) before)",
         r"(config(uration)? file|any node can join|self[- ]register\w*|gossip(ed)? (list|membership))",
         "Take the node set from a signed or on-chain record, and retire old nodes only after new ones prove possession.",
         "Who decides which nodes are in the set, and how would a fake one be rejected?"),
    Rule("CACHE-KEY", "A cache can be poisoned or serve stale content", "medium",
         "cache -> reader",
         r"\b(cach(e|es|ed|ing)|cdn)\b",
         r"(keyed (by|on) (the )?(content )?(hash|commitment|blob id|digest)|content[- ]addressed|verif\w+ before cach\w+)",
         r"(keyed (by|on)|cach(es|ed|e) by) (the )?(file ?name|name|path|url)",
         "Key the cache by content commitment and verify before inserting.",
         "Can one uploader change what another reader gets from the cache?"),
    Rule("ADMIN-SECRET", "A shared long-lived credential controls the nodes", "critical",
         "operator -> storage node",
         r"\b(admin|operators?|management (api|endpoint)|maintenance)\b",
         r"(per[- ]operator|short[- ]lived|hardware key|two[- ]person|multisig|multi[- ]party|sso)",
         r"(shared (admin )?(token|password|key|secret)|same (token|password|key) on (every|all)|static (admin )?(token|key))",
         "Per-operator, short-lived credentials; destructive actions need a second person.",
         "If one operator laptop is stolen, what can the thief do to the whole network?"),
]
BY_ID = {r.id: r for r in RULES}

ACTORS = [
    ("client / uploader", r"\b(client|uploader|user|sdk|wallet)\b"),
    ("upload service", r"\b(publisher|relay|upload (service|endpoint|api)|gateway)\b"),
    ("storage nodes", r"\b(storage nodes?|nodes|replicas?|shards?|slivers?)\b"),
    ("read path / cache", r"\b(aggregator|cache|cdn|reader)\b"),
    ("chain / registry", r"\b(on[- ]chain|chain|contract|registry|ledger)\b"),
    ("operator", r"\b(operators?|admin)\b"),
]

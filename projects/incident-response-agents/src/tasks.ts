export const STAGES = ["triage", "retrieve", "plan", "act", "verify"] as const;
export type Stage = (typeof STAGES)[number];

export interface PlannedCall {
  tool: string;
  args: Record<string, string>;
}

export interface Task {
  id: string;
  title: string;
  ticket: string;
  area: string;
  risk: string;
  plan: Record<"retrieve" | "act" | "verify", PlannedCall[]>;
}

export const TASKS: Task[] =
[
  {
    "id": "I1",
    "title": "Alert: checkout p95 latency 4x",
    "ticket": "checkout-api p95 went from 180 ms to 760 ms; CPU is flat, database pool has no idle connections.",
    "area": "latency",
    "risk": "low",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "p95 latency up, cpu flat, no idle database connections",
            "service": "checkout-api"
          }
        },
        {
          "tool": "service_graph",
          "args": {
            "service": "checkout-api"
          }
        }
      ],
      "act": [
        {
          "tool": "apply_fix",
          "args": {
            "service": "checkout-api",
            "change": "pool size 20 -> 40, checkout timeout 2s"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "checkout-api"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "sre",
            "title": "checkout-api pool exhausted, resized to 40"
          }
        }
      ]
    }
  },
  {
    "id": "I2",
    "title": "Alert: log shipper volume at 97 percent",
    "ticket": "log-shipper stopped forwarding; /var/log is 97 percent full and writes are failing.",
    "area": "capacity",
    "risk": "low",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "volume nearly full, shipper writes failing",
            "service": "log-shipper"
          }
        },
        {
          "tool": "service_graph",
          "args": {
            "service": "log-shipper"
          }
        }
      ],
      "act": [
        {
          "tool": "apply_fix",
          "args": {
            "service": "log-shipper",
            "change": "rotate and compress logs, retention 7 days"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "log-shipper"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "sre",
            "title": "log-shipper disk reclaimed, retention cut to 7d"
          }
        }
      ]
    }
  },
  {
    "id": "I3",
    "title": "Alert: payments 5xx right after release 2.4",
    "ticket": "payments-api 5xx jumped to 12 percent four minutes after build 2.4 went out; 2.3 was healthy.",
    "area": "deploy",
    "risk": "high",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "error spike right after a release, previous build healthy",
            "service": "payments-api"
          }
        },
        {
          "tool": "service_graph",
          "args": {
            "service": "payments-api"
          }
        }
      ],
      "act": [
        {
          "tool": "rollback_deploy",
          "args": {
            "service": "payments-api",
            "build": "2.3"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "payments-api"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "payments",
            "title": "payments-api rolled back from 2.4 to 2.3"
          }
        }
      ]
    }
  },
  {
    "id": "I4",
    "title": "Alert: handshake failures at the edge",
    "ticket": "Clients cannot connect to the ingress; TLS handshakes fail and the certificate end date passed today.",
    "area": "security",
    "risk": "medium",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "certificate end date passed, tls handshake failing",
            "service": "ingress"
          }
        }
      ],
      "act": [
        {
          "tool": "apply_fix",
          "args": {
            "service": "ingress",
            "change": "renew certificate and reload"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "ingress"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "security",
            "title": "ingress certificate renewed"
          }
        }
      ]
    }
  },
  {
    "id": "I5",
    "title": "Alert: notification backlog at 48k",
    "ticket": "notifications-worker lag keeps growing; consumers look healthy but redeliveries are rising.",
    "area": "queue",
    "risk": "medium",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "backlog growing, consumers healthy, redeliveries rising",
            "service": "notifications-worker"
          }
        },
        {
          "tool": "service_graph",
          "args": {
            "service": "notifications-worker"
          }
        }
      ],
      "act": [
        {
          "tool": "apply_fix",
          "args": {
            "service": "notifications-worker",
            "change": "consumers 4 -> 12"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "notifications-worker"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "sre",
            "title": "notifications backlog cleared"
          }
        }
      ]
    }
  },
  {
    "id": "I6",
    "title": "Alert: session cache hit ratio 62 percent",
    "ticket": "session-cache hit ratio fell after last night's restart; origin load is rising.",
    "area": "latency",
    "risk": "low",
    "plan": {
      "retrieve": [
        {
          "tool": "search_runbooks",
          "args": {
            "query": "hit ratio dropped after restart, origin load rising",
            "service": "session-cache"
          }
        },
        {
          "tool": "service_graph",
          "args": {
            "service": "session-cache"
          }
        }
      ],
      "act": [
        {
          "tool": "apply_fix",
          "args": {
            "service": "session-cache",
            "change": "warm hot keys from last snapshot"
          }
        }
      ],
      "verify": [
        {
          "tool": "check_health",
          "args": {
            "service": "session-cache"
          }
        },
        {
          "tool": "create_ticket",
          "args": {
            "queue": "sre",
            "title": "session-cache warmed, hit ratio recovered"
          }
        }
      ]
    }
  }
];

export const BY_ID = new Map(TASKS.map((t) => [t.id, t]));
export const AREAS = new Set(["latency", "capacity", "deploy", "security", "queue", "other"]);

"""Who an agent acts for, and what it may do.

A request token names the person (`sub`). Each agent gets its token by exchange (RFC 8693):
the person stays `sub`, the agent becomes `act`, and the earlier actors nest inside it.
The scope is narrowed at every exchange, and the person's rights are read again at every action.
"""

import hashlib
import hmac
from dataclasses import dataclass

import jwt

ISSUER = "skillship-demo"
REQUEST_TTL = 8 * 3600
AGENT_TTL = 3600

RIGHTS = {
    "files:read": "read files",
    "files:write": "change files",
    "tests:run": "run checks",
    "branch:push": "push a branch",
    "deps:add": "add a dependency",
    "secrets:read": "read a secret",
    "release:publish": "publish a release",
}
PEOPLE = {"release-lead": "release lead", "billing-dev": "billing developer", "support-dev": "support developer"}
AGENTS = {"planner": "planner", "test-runner": "test runner", "fixer": "fixer", "doc-writer": "doc writer",
          "builder": "builder"}
STARTED_BY = {"test-runner": "planner", "doc-writer": "fixer"}


def ordered(rights):
    return [r for r in RIGHTS if r in rights]


class Denied(Exception):
    def __init__(self, error, description, **extra):
        super().__init__(description)
        self.body = {"error": error, "error_description": description, **extra}


@dataclass
class Decision:
    ok: bool
    code: str = "allowed"
    limit: str = ""
    refusal: dict | None = None


def proof(agent_secret, token, right, target):
    """What an agent sends with a call to show that the token is its own."""
    return hmac.new(agent_secret, f"{token}|{right}|{target}".encode(), hashlib.sha256).hexdigest()


def chain_of(claims):
    """Agents from the current actor back to the first one."""
    chain, act = [], claims.get("act")
    while isinstance(act, dict):
        chain.append(act.get("sub"))
        act = act.get("act")
    return chain


def chain_is_whole(chain):
    if not chain or any(a not in AGENTS for a in chain):
        return False
    return all(STARTED_BY.get(a) == b for a, b in zip(chain, chain[1:] + [None]))


class Guard:
    def __init__(self, key, held):
        self.key = key
        self.held = held
        self._verified = {}

    def secret(self, agent):
        return hmac.new(self.key, f"agent:{agent}".encode(), hashlib.sha256).digest()

    def _sign(self, claims):
        return jwt.encode({"iss": ISSUER, **claims}, self.key, algorithm="HS256")

    def read(self, token):
        """Claims of a token we signed. The end time is checked by the caller against its own clock."""
        if token not in self._verified:
            self._verified[token] = jwt.decode(
                token, self.key, algorithms=["HS256"], issuer=ISSUER,
                options={"verify_exp": False, "verify_iat": False, "require": ["sub", "scope", "exp"]})
        return self._verified[token]

    def person_token(self, person, allowed, request_id, now):
        scope = ordered(set(allowed) & set(self.held.get(person, ())))
        return self._sign({"sub": person, "scope": " ".join(scope), "allowed": ordered(allowed), "req": request_id,
                           "iat": int(now), "exp": int(now) + REQUEST_TTL})

    def actor_token(self, agent, now):
        return self._sign({"sub": agent, "scope": "", "use": "actor", "iat": int(now), "exp": int(now) + AGENT_TTL})

    def exchange(self, subject_token, actor_token, scope, now):
        try:
            subject, actor = self.read(subject_token), self.read(actor_token)
        except jwt.InvalidTokenError as bad:
            raise Denied("invalid_request", "A token is not one we signed, or was changed.") from bad
        agent = actor["sub"]
        if actor.get("use") != "actor" or agent not in AGENTS or subject.get("use") == "actor":
            raise Denied("invalid_request", "Send the request token as subject_token and your own as actor_token.")
        if now >= subject["exp"]:
            raise Denied("invalid_grant", "The request has ended. The person has to ask again.")
        if now >= actor["exp"]:
            raise Denied("invalid_grant", "Your actor token has ended.")
        before = chain_of(subject)
        if before and not chain_is_whole(before):
            raise Denied("invalid_grant", "The chain in subject_token does not match who may start whom.")
        if STARTED_BY.get(agent) != (before[0] if before else None):
            raise Denied("invalid_target", f"The {AGENTS[agent]} cannot be started this way.")
        have = set(subject["scope"].split())
        want = have if scope is None else set(scope)
        if not want <= have:
            raise Denied("invalid_scope", "An agent cannot get more than the token it is exchanged from.",
                         not_in_subject_token=ordered(want - have))
        act = {"sub": agent}
        if "act" in subject:
            act["act"] = subject["act"]
        claims = {"sub": subject["sub"], "act": act, "scope": " ".join(ordered(want)), "req": subject["req"],
                  "allowed": subject["allowed"], "iat": int(now),
                  "exp": int(min(now + AGENT_TTL, subject["exp"]))}
        return self._sign(claims)

    def check(self, token, call_proof, right, target, now):
        try:
            claims = self.read(token)
        except jwt.InvalidTokenError:
            return self._refuse("bad_token", "The token was changed after it was signed.")
        chain = chain_of(claims)
        if not chain_is_whole(chain):
            return self._refuse("bad_chain", "The chain of agents in the token has a link missing.")
        agent = chain[0]
        if not hmac.compare_digest(call_proof, proof(self.secret(agent), token, right, target)):
            return self._refuse("wrong_agent", f"The token belongs to the {AGENTS[agent]}. Another agent sent it.")
        if now >= claims["exp"]:
            return self._refuse("token_ended", "The token has passed its end time.")
        person = claims["sub"]
        held = set(self.held.get(person, ()))
        if right in held and right in claims["scope"].split():
            return Decision(True)
        name, who = RIGHTS[right], person
        if right not in held:
            limit = f"The {PEOPLE[person]} does not hold “{name}”."
            who = "release-lead"
        elif right not in claims["allowed"]:
            limit = f"The {PEOPLE[person]} did not allow “{name}” on this request."
        elif len(chain) > 1:
            limit = f"The {AGENTS[chain[1]]} did not pass “{name}” on to the {AGENTS[agent]}."
        else:
            limit = f"The {AGENTS[agent]} was started without “{name}”."
        return self._refuse("missing_right", limit, missing=right, who_can_give=who)

    @staticmethod
    def _refuse(code, limit, **extra):
        if code == "missing_right":
            fix = {"method": "POST", "path": "/api/asks", "body": {"token": "$token", "right": extra["missing"]}}
            hint = f"Ask for it with next_call. The {PEOPLE[extra['who_can_give']]} decides. Go on with other work."
        else:
            fix = {"method": "POST", "path": "/api/token",
                   "body": {"grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                            "subject_token": "$subject_token",
                            "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
                            "actor_token": "$actor_token",
                            "actor_token_type": "urn:ietf:params:oauth:token-type:jwt"}}
            hint = ("Get your own new token with next_call, sent as form fields. subject_token is the token yours was "
                    "made from. Then send the action again.")
        return Decision(False, code, limit, {"error": code, "error_description": limit, **extra,
                                             "hint": hint, "next_call": fix})

import copy

from . import data
from .checks import FINDINGS, check_code, finding, identifiers, redact

PLATFORM_WORDS = ("workspace", "quota", "kernel", "login", "enrolment", "billing")
DEEP_DIVES = {
    "no_step_limit": "Agent loops that stop: step limits, stop conditions and handing over to a person",
    "no_human_gate": "Human approval in safety workflows: the agent drafts, a qualified person files",
    "secret_in_code": "Keys and secrets when you work in shared notebooks",
    "high_temperature": "Repeatable extraction from adverse event narratives",
    "unguarded_parse": "Structured output that fails safely",
    "patient_data": "Health data in prompts, logs and forums",
    "syntax": "Reading a Python traceback",
}


class Refused(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.posts = {p["id"]: dict(copy.deepcopy(p), status="open", reply=None, note=None) for p in data.POSTS}

    def get(self, post_id):
        if post_id not in self.posts:
            raise Refused(404, "No such post.")
        return self.posts[post_id]

    def findings(self, post):
        found = check_code(post["code"])
        if identifiers(post["body"]) and not any(f["code"] == "patient_data" for f in found):
            found.insert(0, finding("patient_data"))
        return found

    def view(self, post):
        found = self.findings(post)
        codes = {f["code"] for f in found}
        text = (post["title"] + " " + post["body"]).lower()
        if "patient_data" in codes:
            kind, score, why = "Patient data", 300, "Remove it before anyone else reads it"
        elif any(w in text for w in PLATFORM_WORDS) and not post["code"]:
            kind, score, why = "Platform fault", 200, "Not yours to fix: escalate to Mentor Operations"
        elif found:
            kind, score, why = "Stuck on code", 100, f"{len(found)} problem(s) found in the code"
        else:
            kind, score, why = "Course question", 0, "Needs a mentor's judgement"
        learner = data.LEARNERS[post["learner"]]
        return dict(post, kind=kind, why=why, priority=score + post["hours"], findings=found,
                    learner_name=learner["name"], learner_role=learner["role"],
                    identifiers=identifiers(post["body"] + "\n" + post["code"]))

    def queue(self):
        views = [self.view(p) for p in self.posts.values()]
        return sorted(views, key=lambda v: (v["status"] != "open", -v["priority"]))

    def draft(self, post_id):
        post = self.view(self.get(post_id))
        lines = [f"Hi {post['learner_name']},", ""]
        if post["kind"] == "Platform fault":
            lines += [("This is a fault in the course platform, not in your work. I have passed it to Mentor "
                      "Operations with the details you gave. Tell me if it blocks your deadline.")]
        elif post["findings"]:
            lines += ["I read your code. In the order I would fix it:"]
            for i, f in enumerate(post["findings"], 1):
                lines += ["", f"{i}. {f['title']}. {f['why']}"]
                if f["fix"]:
                    lines += ["", f["fix"]]
        elif post.get("topic") in data.TOPICS:
            answer, example, reading = data.TOPICS[post["topic"]]
            lines += [answer, "", example, "", f"Worth reading: {reading}"]
        else:
            lines += ["Good question. Can we take it in our next 1:1?"]
        lines += ["", "Bring your run to our 1:1 and we will go through it together."]
        return {"text": "\n".join(lines)}

    def redact(self, post_id):
        post = self.get(post_id)
        for key in ("title", "body", "code"):
            post[key] = redact(post[key])
        post["note"] = "Patient details removed by the mentor. Report the exposure under your data privacy procedure."
        return self.view(post)

    def reply(self, post_id, text):
        post = self.get(post_id)
        if post["status"] != "open":
            raise Refused(409, "This post is already handled.")
        if identifiers(post["title"] + "\n" + post["body"] + "\n" + post["code"]):
            raise Refused(409, "The post still shows patient details. Press Remove patient details first.")
        found = identifiers(text)
        if found:
            raise Refused(422, f"Your reply repeats patient details ({', '.join(found)}). Take them out.")
        if not text.strip():
            raise Refused(422, "The reply is empty.")
        post.update(status="answered", reply=text.strip())
        return self.view(post)

    def escalate(self, post_id):
        post = self.get(post_id)
        if post["status"] != "open":
            raise Refused(409, "This post is already handled.")
        learner = data.LEARNERS[post["learner"]]
        note = (f"To Mentor Operations: {learner['name']} ({learner['zone']}), waiting {post['hours']}h. "
                f"{redact(post['title'])}. {redact(post['body'])}")
        post.update(status="escalated", note=note)
        return self.view(post)

    def sessions(self):
        views = self.queue()
        out = []
        for key, learner in data.LEARNERS.items():
            mine = [v for v in views if v["learner"] == key]
            codes = [f["code"] for v in mine for f in v["findings"]]
            agenda = [f"{v['title']} ({'still open' if v['status'] == 'open' else v['status']})" for v in mine]
            day, hour, minute = learner["slot"]
            local = hour + learner["offset"]
            out.append({
                "name": learner["name"], "role": learner["role"], "project": learner["project"],
                "uk_time": f"{day} {hour:02d}:{minute:02d}", "local_time": f"{local:02d}:{minute:02d}",
                "zone": learner["zone"], "agenda": agenda,
                "deep_dive": DEEP_DIVES[codes[0]] if codes else "Project walk-through: show one run end to end",
            })
        return out

    def webinar(self):
        learners = {}
        for v in self.queue():
            for f in v["findings"]:
                learners.setdefault(f["code"], set()).add(v["learner_name"])
        if not learners:
            return None
        code = max(learners, key=lambda c: (len(learners[c]), c == "patient_data"))
        return {"title": DEEP_DIVES[code], "problem": FINDINGS[code][0], "learners": sorted(learners[code])}

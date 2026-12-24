from helpers import comp, design, flow, lines, sample

from phipath.trace import check

EHR = comp("ehr", "records", holds_patient_data=True)


def rules(d):
    return sorted({f.rule for f in check(d)})


def logged(app_extra="", fields="prompt", **log):
    app = comp("app", "app", **({"removes_identifiers": app_extra} if app_extra else {}))
    return design(lines(EHR, app, comp("log", "log", run_by="supplier", **log)),
                  lines(flow("ehr", "app", "note_text"), flow("app", "log", fields, team_says="no patient data")))


def test_patient_text_is_followed_past_the_label_on_the_diagram():
    f, = check(sample("Visit note drafts"))
    assert f.rule == "no_agreement"
    assert [h["from"] for h in f.path] + [f.path[-1]["to"]] == ["ehr", "drafter", "trace"]
    assert f.path[-1]["carries"] == ["prompt", "completion"]
    assert f.label_wrong


def test_agreement_or_a_tested_removal_step_clears_the_hop_but_a_claimed_one_does_not():
    assert rules(logged()) == ["no_agreement"]
    assert rules(logged(agreement=True)) == []
    assert rules(logged("tested")) == []
    assert rules(logged("claimed")) == ["no_agreement"]
    assert rules(logged("tested", "prompt, member_id")) == ["no_agreement"]


def test_counts_are_safe_and_an_unknown_field_is_not():
    assert rules(logged(fields="tokens, latency")) == []
    assert rules(logged(fields="blob_v2")) == ["no_agreement"]


def test_a_shared_index_needs_the_client_from_the_signed_token():
    def index(split, clients):
        return design(lines(EHR, comp("ix", "index", split_by_client=split), comp("bot", "agent")),
                      lines(flow("ehr", "ix", "document"), flow("ix", "bot", "document")), clients=clients)
    assert rules(index("none", 5)) == ["mixed_clients"]
    assert rules(index("by_request", 5)) == ["mixed_clients"]
    assert rules(index("by_token", 5)) == []
    assert rules(index("none", 1)) == []


def test_the_person_must_survive_every_hop_to_the_record():
    def chain(first, last, person=True):
        people = [comp("nurse", "person")] if person else []
        hops = [flow("nurse", "app", "question", auth="person"), flow("app", "bot", "question", auth=first)]
        return design(lines(*people, comp("app", "app"), comp("bot", "agent"), EHR),
                      lines(*(hops if person else [flow("app", "bot", "tokens")]), flow("ehr", "bot", "note_text", auth=last)))
    assert rules(chain("person", "person")) == []
    assert rules(chain("person", "workload")) == ["lost_identity"]
    # The last hop claims the person, but the hop before it dropped them.
    assert rules(chain("workload", "person")) == ["lost_identity"]
    assert rules(chain("-", "workload", person=False)) == []
    assert rules(chain("-", "shared_key", person=False)) == ["lost_identity"]


def test_a_nightly_job_is_not_tied_to_the_person_who_wrote_the_record():
    d = design(lines(comp("nurse", "person"), EHR, comp("job", "app")),
               lines(flow("nurse", "ehr", "note_text", auth="person"), flow("ehr", "job", "note_text")))
    assert rules(d) == []


def test_a_model_written_entry_needs_a_person_who_can_see_it():
    def write(approval, shown):
        flows = [flow("ehr", "bot", "note_text", auth="person"), flow("m", "bot", "completion"),
                 flow("nurse", "bot", "question", auth="person"),
                 flow("bot", "ehr", "note_text", auth="person", approval=approval)]
        return design(lines(comp("nurse", "person"), EHR, comp("bot", "agent"), comp("m", "model")),
                      lines(*flows, *([flow("bot", "nurse", "summary")] if shown else [])))
    assert rules(write("none", True)) == ["unsigned_write"]
    assert rules(write("person", False)) == ["unsigned_write"]
    assert rules(write("person", True)) == []


def test_employer_sees_no_person_and_no_group_under_eleven():
    def letter(fields, smallest):
        return design(lines(EHR, comp("app", "app"), comp("boss", "employer", run_by="supplier")),
                      lines(flow("ehr", "app", "diagnosis, member_id"),
                            flow("app", "boss", fields, smallest_group=smallest)))
    assert rules(letter("group_counts", 10)) == ["employer_sees"]
    assert rules(letter("group_counts", 11)) == []
    assert rules(letter("diagnosis", 11)) == ["employer_sees"]


def test_patient_data_stays_in_its_country():
    def where(app, stays):
        return design(lines(EHR.replace("[us]", f"[{stays}]"), comp("app", "app", runs_in=app)),
                      flow("ehr", "app", "note_text"), stays=stays)
    assert rules(where("us", "ca")) == ["left_country"]
    assert rules(where("ca", "ca")) == []
    assert rules(where("us", "us, ca")) == ["left_country"]
    assert rules(where("us, ca", "us, ca")) == []


def test_a_loop_in_the_design_ends():
    d = design(lines(EHR, comp("a", "app"), comp("b", "app")),
               lines(flow("ehr", "a", "note_text"), flow("a", "b", "prompt"), flow("b", "a", "prompt")))
    assert rules(d) == []


def test_every_sample_design_has_the_findings_worked_out_by_hand():
    assert {n: rules(sample(n)) for n in (
        "Visit note drafts", "Benefits question assistant", "Referral fax reader", "Care gap outreach agent",
        "Employer trend letter", "Triage notes, Canada", "Staff policy search")} == {
        "Visit note drafts": ["no_agreement"],
        "Benefits question assistant": ["mixed_clients", "no_agreement"],
        "Referral fax reader": ["lost_identity", "unsigned_write"],
        "Care gap outreach agent": ["lost_identity", "no_agreement", "unsigned_write"],
        "Employer trend letter": ["employer_sees"],
        "Triage notes, Canada": ["left_country", "no_agreement"],
        "Staff policy search": []}

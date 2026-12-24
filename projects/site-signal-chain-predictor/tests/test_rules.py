from datetime import date

from signalchain import rules

PARCELS = {"14": ["14 quarry st", "parcel 0412-014"], "16": ["16 quarry st"], "18": ["18 quarry st"]}
AS_OF = date(2026, 3, 2)


def rec(rid, when, place, kind, agent=None):
    return {"id": rid, "date": when, "place": place, "kind": kind, "agent": agent}


def run(*records):
    result = rules.analyse(list(records), PARCELS, AS_OF)
    return result, {e["id"]: e for e in result["events"]}


def test_the_same_address_written_three_ways_is_one_lot():
    for place in ("14 Quarry Street", "14 QUARRY ST.", "Parcel 0412-014"):
        assert rules.resolve(place, PARCELS) == "14"
    assert rules.resolve("14 Quarry Lane", PARCELS) is None


def test_two_reports_of_one_event_count_once():
    one, _ = run(rec("R1", "2025-10-02", "14 Quarry St", "listing"))
    two, events = run(rec("R1", "2025-10-02", "14 Quarry St", "listing"),
                      rec("R2", "2025-10-04", "Parcel 0412-014", "listing"))
    assert two["score"] == one["score"]
    assert events["R2"]["status"] == "echo" and "R1" in events["R2"]["reason"]


def test_a_private_life_event_alone_never_makes_a_lead():
    result, _ = run(rec("R1", "2025-07-01", "14 Quarry St", "life_event"),
                    rec("R2", "2025-09-01", "16 Quarry St", "life_event"),
                    rec("R3", "2025-11-01", "18 Quarry St", "life_event"))
    assert result["score"] <= 15 and result["band"] == "Leave"


def test_a_follow_on_counts_for_more_only_in_order_and_in_time():
    cause = rec("R1", "2025-07-01", "14 Quarry St", "life_event")
    _, soon = run(cause, rec("R2", "2025-10-01", "14 Quarry St", "listing"))
    _, before = run(cause, rec("R2", "2025-06-01", "14 Quarry St", "listing"))
    assert soon["R2"]["points"] > before["R2"]["points"]
    assert "follows R1" in soon["R2"]["reason"]


def test_work_done_by_the_previous_owner_and_old_news_do_not_count():
    _, events = run(rec("R1", "2025-02-01", "14 Quarry St", "site_survey"),
                    rec("R2", "2026-01-12", "14 Quarry St", "company_sale", "A"),
                    rec("R3", "2024-05-03", "18 Quarry St", "site_survey"),
                    rec("R4", "2026-02-02", "14 Quarry Lane", "listing"))
    assert events["R1"]["status"] == "out_of_order"
    assert events["R3"]["status"] == "expired"
    assert events["R4"]["status"] == "elsewhere"
    assert events["R1"]["points"] == events["R3"]["points"] == events["R4"]["points"] == 0


def test_one_agent_behind_two_company_names_is_an_assembly_and_a_cancelled_sale_breaks_it():
    sales = [rec("R1", "2026-01-12", "14 Quarry St", "company_sale", "A"),
             rec("R2", "2025-11-20", "16 Quarry St", "company_sale", "A")]
    joined, _ = run(*sales)
    assert joined["links"][0]["records"] == ["R2", "R1"] and joined["band"] == "Pursue"

    apart, _ = run(sales[0], {**sales[1], "agent": "B"})
    assert apart["links"] == [] and apart["score"] < joined["score"]

    broken, events = run(*sales, rec("R3", "2026-03-01", "16 Quarry St", "sale_cancelled"))
    assert events["R2"]["status"] == "retracted" and "R3" in events["R2"]["reason"]
    assert events["R3"]["status"] == "cancels"
    assert broken["links"] == [] and broken["score"] < joined["score"]


def test_an_agent_that_files_for_many_companies_is_not_a_link():
    def sales(companies):
        return [{**rec("R1", "2026-01-12", "14 Quarry St", "company_sale", "A"), "agent_companies": companies},
                {**rec("R2", "2025-11-20", "16 Quarry St", "company_sale", "A"), "agent_companies": companies}]

    small, _ = run(*sales(3))
    mass, _ = run(*sales(2400))
    assert small["links"] and not small["not_links"]
    assert mass["links"] == [] and mass["not_links"][0]["records"] == ["R2", "R1"]
    assert mass["score"] == 36 and small["score"] == 65


def test_protection_blocks_the_project_and_nothing_is_ever_certain():
    strong = [rec("R1", "2026-01-12", "14 Quarry St", "company_sale", "A"),
              rec("R2", "2026-01-20", "16 Quarry St", "company_sale", "A"),
              rec("R3", "2026-02-10", "14 Quarry St", "preapplication"),
              rec("R4", "2026-02-20", "14 Quarry St", "demolition_permit")]
    result, _ = run(*strong)
    assert result["score"] <= 95
    blocked, _ = run(*strong, rec("R5", "2026-02-25", "18 Quarry St", "protected"))
    assert blocked["score"] <= 10 and blocked["band"] == "Leave" and "R5" in blocked["limit"]

from lakecheck.score import score


def test_the_second_set_of_cases_scores_as_the_page_says():
    result = score("second")
    assert (result["faults"], result["clean"]) == (64, 32)
    assert (result["found"], result["stopped"]) == (64, 0), result["missed"]

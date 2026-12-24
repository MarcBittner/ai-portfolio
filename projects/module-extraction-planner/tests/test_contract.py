import yaml
from helpers import PAY, parsed, plan

from extraction.boundary import boundary
from extraction.contract import contracts


def docs(module, *requests, designs=None):
    pair = contracts(boundary(module, parsed(*requests), plan(), designs))
    return {k: yaml.safe_load(v) for k, v in pair.items()}


def test_the_side_that_is_written_offers_a_command_with_a_required_key():
    other = ("quotes#bind", [("policies", "INSERT INTO policies (number) VALUES (1)")])
    d = docs("billing", PAY, other)
    assert set(d) == {"core-for-billing"}
    op = d["core-for-billing"]["paths"]["/operations/payments-create"]["post"]
    assert op["parameters"][0] == {"$ref": "#/components/parameters/IdempotencyKey"}
    body = op["requestBody"]["content"]["application/json"]["schema"]["properties"]
    assert list(body["policies"]["properties"]) == ["paid_months"]
    assert d["core-for-billing"]["components"]["parameters"]["IdempotencyKey"]["required"] is True


def test_the_leaving_module_offers_what_the_rest_uses():
    d = docs("policies", PAY, ("invoices#index", [("billing", "SELECT terms.id FROM terms WHERE id = 1")] * 5))
    paths = d["policies"]["paths"]
    assert "/operations/payments-create" in paths
    assert paths["/terms"]["get"]["parameters"][0]["name"] == "ids"


def test_a_reservation_can_be_released():
    tx = ("DunningJob", [("billing", "BEGIN"), "SELECT * FROM policies FOR UPDATE", "UPDATE payments SET x = 1", "COMMIT"])
    paths = docs("billing", tx)["core-for-billing"]["paths"]
    assert "delete" in paths["/reservations/{key}"] and "/reservations/dunning-job" in paths


def test_the_file_has_no_yaml_anchors():
    for text in contracts(boundary("policies", parsed(PAY), plan())).values():
        assert "&id" not in text

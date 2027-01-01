"""The commands as they would be sent, against the documented form. Nothing is sent."""

from hubspot.crm.deals import SimplePublicObjectInputForCreate as DealBody
from hubspot.crm.line_items import ApiClient, SimplePublicObjectInputForCreate

from mondaysetup.setup import set_up


def commands(proposal, part):
    return set_up(proposal)["parts"][part]["commands"]


def test_line_items_are_accepted_by_the_hubspot_client_unchanged():
    items = commands("d2-church-school", "invoices")
    assert items and all(c["request"] == "POST /crm/v3/objects/line_items" for c in items)
    for c in items:
        model = SimplePublicObjectInputForCreate(**{
            "properties": c["body"]["properties"], "associations": c["body"]["associations"]})
        assert ApiClient().sanitize_for_serialization(model) == c["body"]
        props = c["body"]["properties"]
        assert set(props) <= {"name", "quantity", "price", "recurringbillingfrequency",
                              "hs_recurring_billing_period", "hs_recurring_billing_start_date"}
        assert c["body"]["associations"][0]["types"] == [
            {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 20}]
    first = items[0]["body"]["properties"]
    assert (first["recurringbillingfrequency"], first["hs_recurring_billing_period"],
            first["hs_recurring_billing_start_date"], first["price"]) == ("monthly", "P6M", "2027-01-01", "3000.00")


def test_deal():
    (deal,) = commands("d2-church-school", "contract")
    assert deal["request"] == "POST /crm/v3/objects/deals"
    DealBody(properties=deal["body"]["properties"], associations=[])
    assert deal["body"]["properties"] == {
        "dealname": "Quillfield Parish School", "dealstage": "closedwon", "pipeline": "default", "amount": "36540.00"}


def test_shared_mailbox_and_full_access():
    lines = [c["line"] for c in commands("d2-church-school", "mailbox")]
    assert lines[0] == ("New-Mailbox -Shared -Name 'Quillfield Parish School' "
                        "-DisplayName 'Quillfield Parish School' -Alias quillfieldparishschool")
    assert lines[1] == ("Add-MailboxPermission -Identity quillfieldparishschool -User 'noor@example.org' "
                        "-AccessRights FullAccess -InheritanceType All")
    assert len(lines) == 3


def test_folder_and_invite():
    folder, invite = commands("d2-church-school", "folder")[:2]
    assert folder["request"] == "POST /v1.0/drives/{drive-id}/items/{schools-folder-id}/children"
    assert folder["body"] == {"name": "Quillfield Parish School", "folder": {},
                              "@microsoft.graph.conflictBehavior": "fail"}
    assert invite["request"] == "POST /v1.0/drives/{drive-id}/items/{new-folder-id}/invite"
    assert invite["body"] == {"recipients": [{"email": "noor@example.org"}, {"email": "marisol@example.org"}],
                              "roles": ["write"], "requireSignIn": True, "sendInvitation": False}

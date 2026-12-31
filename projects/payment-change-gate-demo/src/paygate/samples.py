"""Made-up changes to a made-up accounting-system payment connector."""

CSHARP_RISKY = """[HttpPost("invoices/{invoiceId}/pay")]
public async Task<IActionResult> Pay(string invoiceId, PayRequest request)
{
    var apiKey = "sk_demo_not_a_real_key";
    logger.LogInformation("pay request {0}", request);
    var card = request.CardNumber;
    try
    {
        var result = await gateway.Charge(card, request.Amount);
        invoices.MarkPaid(invoiceId, result.Id);
    }
    catch (TimeoutException)
    {
        invoices.SetStatus(invoiceId, "declined");
    }
    return Ok();
}
"""

CSHARP_FIXED = """[Authorize]
[EnableRateLimiting("pay")]
[HttpPost("invoices/{invoiceId}/pay")]
public async Task<IActionResult> Pay(string invoiceId, PayRequest request)
{
    var invoice = await invoices.Find(invoiceId);
    if (invoice.MerchantId != User.MerchantId()) return Forbid();
    var key = $"pay-{invoice.Id}-{invoice.Version}";
    try
    {
        var result = await gateway.Charge(request.PaymentToken, invoice.Due, idempotencyKey: key);
        invoices.MarkPaid(invoice.Id, result.Id);
    }
    catch (TimeoutException)
    {
        invoices.SetStatus(invoice.Id, "pending_confirmation");
        reconciliation.Enqueue(key);
    }
    return Accepted();
}
"""

ERP_SAVE = """class AccountMove(models.Model):
    _inherit = "account.move"

    def write(self, vals):
        result = super().write(vals)
        if vals.get("auto_collect"):
            self.gateway().charge(self.payment_token_id.ref, self.amount_residual)
        return result
"""

ERP_ROUTE = """class PaymentLink(http.Controller):
    @http.route("/pay/status/<int:invoice_id>", auth="public", type="json")
    def status(self, invoice_id):
        invoice = request.env["account.move"].sudo().browse(invoice_id)
        return {"due": invoice.amount_residual, "customer": invoice.partner_id.name}
"""


def _facts(**over):
    facts = {
        "significant": True,
        "design_note": True,
        "checklist": True,
        "second_reviewer": True,
        "failure_tests": True,
        "training": True,
        "supported": "2023.2, 2024.1, 2025.1",
        "tested": "2023.2, 2024.1, 2025.1",
        "open_critical": 0,
        "open_high": 0,
    }
    return facts | over


SAMPLES = [
    {
        "id": "pay-risky",
        "title": "Pay-invoice endpoint, first draft (C#)",
        "code": CSHARP_RISKY,
        "facts": _facts(design_note=False, second_reviewer=False, failure_tests=False, tested="2025.1"),
    },
    {"id": "pay-fixed", "title": "Pay-invoice endpoint, after review (C#)", "code": CSHARP_FIXED, "facts": _facts()},
    {
        "id": "auto-collect",
        "title": "Auto-collect on invoice save (Python, ERP module)",
        "code": ERP_SAVE,
        "facts": _facts(tested="2024.1, 2025.1"),
    },
    {
        "id": "status-link",
        "title": "Public payment-status link (Python, ERP module)",
        "code": ERP_ROUTE,
        "facts": _facts(significant=False, design_note=False),
    },
]

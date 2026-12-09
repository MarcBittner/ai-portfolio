package target

// GetInvoice returns an invoice to a signed-in user of tenant "acme".
func GetInvoice(w *World, id string) string {
	const caller = "acme"
	inv, ok := w.Invoices[id]
	if !ok || caller == "" {
		return "not found"
	}
	return inv.Tenant + " " + inv.Total
}

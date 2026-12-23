using Microsoft.EntityFrameworkCore;

namespace BillingDesk.Api;

public sealed class Invoice
{
    public int Id { get; set; }
    public string Number { get; set; } = "";
    public string Customer { get; set; } = "";
    public string Status { get; set; } = "Open";
    public bool Voided { get; set; }
    public decimal Linehaul { get; set; }
    public decimal Accessorials { get; set; }
    public decimal WaitHours { get; set; }
    public bool Refrigerated { get; set; }
}

public sealed class BillingDb(DbContextOptions<BillingDb> options) : DbContext(options)
{
    public DbSet<Invoice> Invoices => Set<Invoice>();

    protected override void OnModelCreating(ModelBuilder model)
    {
        var invoice = model.Entity<Invoice>();
        invoice.Property(i => i.Id).ValueGeneratedNever();
        invoice.Property(i => i.Linehaul).HasPrecision(12, 2);
        invoice.Property(i => i.Accessorials).HasPrecision(12, 2);
        invoice.Property(i => i.WaitHours).HasPrecision(6, 2);
        invoice.HasIndex(i => new { i.Status, i.Voided });
    }
}

public static class Seed
{
    static readonly string[] Customers = ["Harbor Produce", "Ridge Lumber", "Canyon Dairy", "Summit Paper", "Lakeside Tools"];

    public static IEnumerable<Invoice> Invoices() => Enumerable.Range(1, 40).Select(n => new Invoice
    {
        Id = n,
        Number = $"INV-{1000 + n}",
        Customer = Customers[n % Customers.Length],
        Status = n % 9 == 0 ? "Disputed" : n % 4 == 0 ? "Paid" : "Open",
        Voided = n % 13 == 0,
        Linehaul = 600m + n * 37 + 0.25m,
        Accessorials = n % 3 == 0 ? 85m + n : 0m,
        WaitHours = (n % 7) * 0.75m,
        Refrigerated = n % 5 == 0,
    });
}

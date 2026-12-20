using System.Text.Json;
using LedgerDomain.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower);
var app = builder.Build();
var bank = new Bank();

app.UseDefaultFiles();
app.UseStaticFiles();

IResult Guarded(Func<object> f)
{
    try { return Results.Ok(f()); }
    catch (RuleViolation v) { return Results.UnprocessableEntity(new { rule = v.Rule, message = v.Message }); }
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", aggregates = new[] { "Customer", "Account", "Transfer" } }));

app.MapGet("/api/state", () => bank.Run(() => new
{
    customers = bank.Customers.Values.Select(c => new { c.Id, c.Name, kyc = c.Kyc.ToString(), c.VerifiedBy }).ToList(),
    accounts = bank.Accounts.Values.Select(a => new { a.Id, a.CustomerId, a.Balance, a.Frozen }).ToList(),
    transfers = bank.Transfers.Values.Select(t => new { t.Id, t.From, t.To, t.Amount, t.RequestedBy, t.ApprovedBy, status = t.Status.ToString() }).ToList(),
    audit = bank.Audit.Entries.ToList(),
    chain_broken_at = bank.Audit.FirstBrokenSeq(),
}));

app.MapPost("/api/scenario/{name}", (string name) => Guarded(() => bank.Scenario(name)));
app.MapPost("/api/reset", () => { bank.Reset(); return Results.Ok(new { ok = true }); });

app.MapPost("/api/customers", (NewCustomer b) => Guarded(() => bank.Register(b.Name ?? "")));
app.MapPost("/api/customers/{id}/verify", (string id, Officer b) => Guarded(() => bank.Decide(id, b.By ?? "officer", true)));
app.MapPost("/api/customers/{id}/reject", (string id, Officer b) => Guarded(() => bank.Decide(id, b.By ?? "officer", false)));
app.MapPost("/api/accounts", (NewAccount b) => Guarded(() => bank.OpenAccount(b.CustomerId ?? "")));
app.MapPost("/api/accounts/{id}/deposit", (string id, Amount b) => Guarded(() => bank.Deposit(id, b.Value)));
app.MapPost("/api/accounts/{id}/withdraw", (string id, Amount b) => Guarded(() => bank.Withdraw(id, b.Value)));
app.MapPost("/api/transfers", (NewTransfer b) => Guarded(() => bank.RequestTransfer(b.From ?? "", b.To ?? "", b.Value, b.By ?? "")));
app.MapPost("/api/transfers/{id}/approve", (string id, Officer b) => Guarded(() => bank.Approve(id, b.By ?? "")));

app.Run();

public sealed record NewCustomer(string? Name);
public sealed record NewAccount(string? CustomerId);
public sealed record Officer(string? By);
public sealed record Amount(decimal Value);
public sealed record NewTransfer(string? From, string? To, decimal Value, string? By);

public partial class Program;

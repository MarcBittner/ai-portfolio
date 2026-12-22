using CutoverDesk.Domain;
using Microsoft.AspNetCore.Mvc;

namespace CutoverDesk.Controllers;

public sealed record Board(Reconciliation Data, List<Replay> Replays, Conversion Connection, List<(Query Query, Conversion Result)> Queries);
public sealed record FormPage(VoucherInput Input, List<string> Errors, List<(Voucher Voucher, string EnteredBy)> Entered, string User);
public sealed record SqlPage(string Input, Conversion? Result, Conversion Connection);

public sealed class HomeController(Desk desk) : Controller
{
    [HttpGet("/")]
    public IActionResult Index() => View(new Board(desk.Reconcile(), desk.ParallelRun(),
        Db2Converter.ConnectionString(Desk.Db2Connection),
        Desk.Queries.Select(q => (q, Db2Converter.Convert(q.Db2))).ToList()));

    [HttpGet("/data")]
    public IActionResult Data() => View(desk.Reconcile());

    [HttpPost("/data/reload")]
    public IActionResult Reload()
    {
        desk.Reload();
        return RedirectToAction(nameof(Data));
    }

    [HttpGet("/sql")]
    public IActionResult Sql() => View(new SqlPage(Desk.Queries[0].Db2, null, Db2Converter.ConnectionString(Desk.Db2Connection)));

    [HttpPost("/sql")]
    public IActionResult Sql(string? db2)
    {
        var input = (db2 ?? "").Length > 4000 ? db2![..4000] : db2 ?? "";
        return View(new SqlPage(input, Db2Converter.Convert(input), Db2Converter.ConnectionString(Desk.Db2Connection)));
    }

    [HttpGet("/form")]
    public IActionResult Form() => Page(new VoucherInput
    {
        Vendor = "Cedar Lab Supply", Tin = "000481516", Amount = "1284.50", ServiceDate = "2026-11-03", Fund = "0100",
    }, []);

    [HttpPost("/form")]
    public IActionResult Form(VoucherInput input, string? user)
    {
        var who = Known(user);
        var (voucher, errors) = desk.Enter(input, who);
        if (voucher is null) return Page(input, errors, who);
        TempData["message"] = $"Saved {voucher.Number}. It is waiting for a supervisor.";
        return RedirectToAction(nameof(Form));
    }

    [HttpPost("/approve")]
    public IActionResult Approve(string number, string? user)
    {
        TempData["message"] = desk.Approve(number ?? "", Known(user)) ?? $"Approved {number}.";
        return RedirectToAction(nameof(Form));
    }

    [HttpGet("/audit")]
    public IActionResult Audit() => View(desk.Audit());

    [HttpPost("/reset")]
    public IActionResult Reset()
    {
        desk.Reset();
        return RedirectToAction(nameof(Index));
    }

    static string Known(string? user) => Desk.Users.Contains(user) ? user! : Desk.Users[0];

    ViewResult Page(VoucherInput input, List<string> errors, string? user = null) =>
        View("Form", new FormPage(input, errors, desk.Entered(), user ?? Desk.Users[0]));
}

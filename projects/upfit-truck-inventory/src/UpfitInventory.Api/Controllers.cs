using System.ComponentModel.DataAnnotations;
using Microsoft.AspNetCore.Mvc;

namespace UpfitInventory.Api;

public record ReservationRequest([Required, StringLength(60, MinimumLength = 1)] string Buyer, int ExpectedVersion);

public record EventRequest(
    [Required, StringLength(64)] string EventId,
    [Required, StringLength(16)] string Stock,
    [Range(1, 1_000_000)] int Sequence,
    [Required, StringLength(20)] string Stage,
    [Required, StringLength(16)] string BodyCode);

public record RuleRequest([Range(0, 24)] int CaToleranceIn, bool CountBodyWeight, [Range(0, 3000)] int CrewAndFuelLb);

[ApiController]
[Route("api/v1")]
public sealed class InventoryController(IStore store, Search search, Listing listing) : ControllerBase
{
    [HttpGet("catalog")]
    public async Task<IActionResult> Get() => Ok(new { store = store.Kind, bodies = Catalog.Bodies, trucks = await store.Trucks() });

    [HttpGet("search")]
    public async Task<IActionResult> Find([FromQuery, Required] string bodyType, [FromQuery, Range(0, 40000)] int minPayloadLb)
    {
        if (Catalog.Bodies.All(b => b.Type != bodyType)) return BadRequest(new { detail = "Unknown body type" });
        return Ok(await search.Find(bodyType, minPayloadLb));
    }

    [HttpPost("trucks/{stock}/reservations")]
    public async Task<IActionResult> Reserve(string stock, ReservationRequest request)
    {
        var result = await store.Reserve(stock, request.Buyer.Trim(), request.ExpectedVersion);
        if (result.Reserved) search.Invalidate();
        return result.Reserved ? StatusCode(201, result) : result.Truck is null ? NotFound(result) : Conflict(result);
    }

    [HttpPost("upfitter-events")]
    public async Task<IActionResult> Apply(EventRequest r)
    {
        var entry = await store.Apply(new UpfitEvent(r.EventId, r.Stock, r.Sequence, r.Stage, r.BodyCode));
        if (entry.Outcome == "Applied") search.Invalidate();
        return Ok(entry);
    }

    [HttpGet("upfitter-events")]
    public async Task<IActionResult> Feed() => Ok(await store.Feed());

    [HttpPost("rule-reviews")]
    public async Task<IActionResult> Review(RuleRequest r) =>
        Ok(RuleReview.Run(new RuleSet(r.CaToleranceIn, r.CountBodyWeight, r.CrewAndFuelLb), await store.Trucks()));

    [HttpPost("trucks/{stock}/listing")]
    public async Task<IActionResult> Draft(string stock, [FromQuery] string? bodyCode)
    {
        var truck = (await store.Trucks()).FirstOrDefault(t => t.Chassis.Stock == stock);
        if (truck is null) return NotFound(new { detail = "No such chassis" });
        var body = Catalog.Body(truck.BodyCode ?? bodyCode);
        if (body is null || !FitRules.Check(truck.Chassis, body, 0).Fits) return BadRequest(new { detail = "Pick a body that fits this chassis" });
        return Ok(await listing.Draft(truck, body));
    }

    [HttpPost("reset")]
    public async Task<IActionResult> Reset()
    {
        await store.Reset();
        search.Invalidate();
        return NoContent();
    }
}

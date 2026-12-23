using CardCustody.Api;
using Xunit;

public class RulesTests
{
    private static CardState Card(string status, int? at = null, int? transfer = null) => new("PC-000001", status, at, transfer, at is null ? null : "Head office");

    [Theory]
    [InlineData(CardAction.Receive)]
    [InlineData(CardAction.Dispatch)]
    [InlineData(CardAction.CheckIn)]
    [InlineData(CardAction.Destroy)]
    public void Destroyed_cards_take_no_further_action(CardAction action) =>
        Assert.Equal("already destroyed", Rules.Problem(action, "PC-000001", Card("destroyed"), 1, 1));

    [Fact]
    public void Only_cards_held_here_can_leave_or_be_destroyed()
    {
        Assert.Null(Rules.Problem(CardAction.Destroy, "PC-000001", Card("in_stock", 1), 1));
        Assert.Equal("held at Head office, not here", Rules.Problem(CardAction.Dispatch, "PC-000001", Card("in_stock", 1), 2));
        Assert.Equal("in transit, not here", Rules.Problem(CardAction.Destroy, "PC-000001", Card("in_transit", transfer: 4), 1));
    }

    [Fact]
    public void A_missing_card_can_only_be_received_again()
    {
        Assert.Null(Rules.Problem(CardAction.Receive, "PC-000001", Card("missing", transfer: 4), 2));
        Assert.NotNull(Rules.Problem(CardAction.Destroy, "PC-000001", Card("missing", transfer: 4), 2));
    }

    [Theory]
    [InlineData("4111111111111111")]
    [InlineData("PC-12")]
    [InlineData("")]
    public void Anything_that_is_not_a_stock_barcode_is_refused(string scanned) =>
        Assert.StartsWith("not a card stock barcode", Rules.Problem(CardAction.Receive, scanned, null, 1));

    [Fact]
    public void Csv_cells_cannot_start_a_spreadsheet_formula() => Assert.Equal("'=1+1", Csv.Cell("=1+1"));
}

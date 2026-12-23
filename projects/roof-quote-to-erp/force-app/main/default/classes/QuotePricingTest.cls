@IsTest
private class QuotePricingTest {
    @IsTest
    static void appliesDiscountsInOrder() {
        Assert.areEqual(804.69, QuotePricing.netPrice(1000, 0.12, 200, 0.0573));
    }

    @IsTest
    static void asksFinanceOverTwentyTwoPercent() {
        Assert.areEqual(new List<String>{ 'Sales manager', 'Finance' }, QuotePricing.approvals(100, 77));
    }
}

public with sharing class QuotePricing {
    public static Decimal netPrice(Decimal listPrice, Decimal tierRate, Integer squares, Decimal repRate) {
        Decimal volumeRate = squares >= 500 ? 0.06 : (squares >= 200 ? 0.03 : 0);
        Decimal running = listPrice;
        for (Decimal rate : new List<Decimal>{ tierRate, volumeRate, repRate }) {
            running -= (running * rate).setScale(2, System.RoundingMode.HALF_UP);
        }
        return running;
    }

    public static List<String> approvals(Decimal listPrice, Decimal net) {
        Decimal discount = 1 - net / listPrice;
        List<String> needed = new List<String>();
        if (discount > 0.15) {
            needed.add('Sales manager');
        }
        if (discount > 0.22) {
            needed.add('Finance');
        }
        return needed;
    }
}

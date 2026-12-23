package dev.playcheck;

import java.math.BigDecimal;

public record Account(String id, String label, String homeState, int age, String kyc, boolean mfa,
        boolean knownDevice, boolean selfExcluded, BigDecimal weeklyLossLimit, BigDecimal weekLoss,
        BigDecimal openStake) {

    /** Open stakes count against the limit because every one of them can still be lost. */
    public BigDecimal lossRoom() {
        return weeklyLossLimit.subtract(weekLoss).subtract(openStake).max(BigDecimal.ZERO);
    }
}

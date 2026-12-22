<?php

declare(strict_types=1);

namespace Matcher;

final class Sample
{
    public const FEED = <<<'CSV'
    txn_id,date,merchant,amount,currency,cardholder
    TX-1001,2026-03-02,SQ *BLUEFERN CAFE,18.40,USD,Priya N.
    TX-1002,2026-03-03,HARBORCAB 0442,32.75,USD,Sam O.
    TX-1003,2026-03-03,LUMEN HOTEL AUSTIN,412.60,USD,Priya N.
    TX-1004,2026-03-04,OAKTABLE BISTRO,101.48,USD,Dana K.
    TX-1005,2026-03-05,PAPERHOUSE SUPPLY CO,64.99,USD,Sam O.
    TX-1006,2026-03-05,CLOUDPIER SOFTWARE,29.00,USD,Dana K.
    TX-1007,2026-03-06,MARISOL TAPAS MADRID,46.12,USD,Priya N.
    TX-1008,2026-03-06,HARBORCAB 0917,21.00,USD,Sam O.
    TX-1009,2026-03-06,HARBORCAB 0918,21.00,USD,Sam O.
    TX-1010,2026-03-07,NORTHLINE AIR,289.30,USD,Dana K.
    CSV;

    public const RECEIPTS = [
        "Bluefern Cafe\n2026-03-02 08:14\nFlat white      5.20\nBreakfast roll 13.20\nSubtotal       18.40\nTOTAL          18.40 USD\nThank you!",
        "HarborCab\n2026-03-03\nAirport to downtown\nFare           29.75\nAirport fee     3.00\nTOTAL          32.75",
        "Lumen Hotel\n2026-03-03\n2 nights        360.00\nOccupancy tax    52.60\nAmount due      412.60",
        "Oaktable Bistro\n2026-03-04\nDinner, 3 guests 78.00\nTax               6.74\nTotal            84.74\nTip: ______",
        "Paperhouse Supply\n2026-03-05\nToner cartridge  59.99\nPens              5.00\nTOTAL            64.99",
        "Marisol Tapas\n2026-03-06\nMenu del dia     38.00\nIVA 10%           3.80\nTotal            41.80 EUR",
        "HarborCab\n2026-03-06\nOffice to client\nTOTAL          21.00",
        "Bluefern Cafe\n2026-03-02 08:14\nREPRINT\nTOTAL          18.40 USD",
        "Greenway Parking\n2026-03-06\nDay rate\nTOTAL          24.00",
    ];
}

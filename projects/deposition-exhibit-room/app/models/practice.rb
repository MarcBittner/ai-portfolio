# An invented contract dispute: a steel supplier delivered late and the builder claims delay costs.
module Practice
  CAPTION = "Harbor Point Builders v. Delmar Steel Supply"
  WITNESS = "R. Alvarez, project superintendent"

  EXHIBITS = [
    { title: "Purchase order 4471", source: "DS-000112 to DS-000113", pages: [
      "PURCHASE ORDER 4471\n\nBuyer: Harbor Point Builders\nSeller: Delmar Steel Supply\n\nStructural steel, 212 tons, per drawing set S-3.\nDelivery to site: no later than 4 March.\nUnit price held for 60 days.",
      "TERMS\n\n7. Time is of the essence.\n8. Seller gives written notice of any expected delay within two business days of learning of it.\n9. Liquidated damages: $2,400 per calendar day after the delivery date."
    ] },
    { title: "Email: mill schedule slip", source: "DS-000389", pages: [
      "From: Delmar dispatch\nTo: Delmar sales\nDate: 19 February\nSubject: mill schedule\n\nThe mill moved our heat to the week of 11 March. The 4 March date is not going to happen.\n\nHold off telling Harbor Point until we know whether a second mill can cover."
    ] },
    { title: "Site daily report, 6 March", source: "HP-000954 to HP-000955", pages: [
      "DAILY REPORT 6 MARCH\nPrepared by: R. Alvarez\n\nCrane on site, crew of six idle from 07:00.\nNo steel delivered. No notice received.\nCalled Delmar 09:15, no answer.",
      "DAILY REPORT 6 MARCH (continued)\n\n13:40 Delmar sales called. Said delivery slips to 18 March.\nCrane released 14:00.\nPhotos 41 to 47 attached."
    ] },
    { title: "Change order 12", source: "HP-001020", pages: [
      "CHANGE ORDER 12\n\nOwner-directed revision to the connection details on gridlines C to E.\nIssued: 27 February.\nSteel affected: 38 tons.\nSchedule effect: to be determined."
    ] },
    { title: "Text messages, superintendent and foreman", source: "HP-001388", pages: [
      "8 March\n\nForeman: any word on the steel?\nAlvarez: the 18th now\nForeman: is that the delay or the C-E redraw?\nAlvarez: honestly some of both"
    ] }
  ].freeze
end

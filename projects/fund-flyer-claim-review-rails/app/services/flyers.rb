module Flyers
  PP = "Past performance does not guarantee future results.".freeze

  ALL = {
    "income" => {
      title: "Northfield Income Fund: retail flyer",
      claims: [
        ["The Northfield Income Fund is the best way to earn monthly income.",
         "The Northfield Income Fund aims to pay monthly income."],
        ["Investors receive guaranteed payments every month.",
         "The fund seeks to pay investors every month, and payments can vary."],
        ["The fund returned 11.4% gross over the past year.",
         "Since inception the fund returned 7.2% gross and 6.3% net per year."],
        ["\"I sleep better now,\" says a client since 2021.",
         "\"I sleep better now,\" says a client since 2021, who was not paid for this statement."],
        ["It is a safe place for retirement savings.",
         "It is designed for retirement savings, and you can lose money."],
        ["Our team reviews every holding each quarter.", ""],
        [PP, ""]
      ]
    },
    "growth" => {
      title: "Cedar Row Growth Fund: postcard",
      claims: [
        ["In back-tested results our strategy avoided most market drops.",
         "Our strategy is designed to limit losses when markets drop."],
        ["The fund returned 9.8% net since inception.", ""],
        ["We put your best interests first.", ""],
        [PP, ""]
      ]
    },
    "clean" => {
      title: "Harbor Lane Bond Fund: fact card",
      claims: [
        ["The Harbor Lane Bond Fund holds investment-grade bonds.", ""],
        ["Since inception the fund returned 4.1% net per year.", ""],
        ["Bond prices fall when interest rates rise, and you can lose money.", ""],
        [PP, ""]
      ]
    }
  }.freeze

  module_function

  def text(key) = ALL.fetch(key)[:claims].map(&:first).join("\n")

  def suggestion(claim)
    ALL.each_value { |f| f[:claims].each { |c, fix| return fix if c == claim } }
    ""
  end
end

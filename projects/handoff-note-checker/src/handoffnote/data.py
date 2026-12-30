"""Made-up calls. Each line is (speaker, words); `truth` is what a careful listener would write down."""


def _c(cid, title, turns, **truth):
    return {"id": cid, "title": title, "text": "\n".join(f"{'Agent' if who == 'A' else 'Caller'}: {said}" for who, said in turns), "truth": truth}


CALLS = [
    _c("buy-1", "Buying a first home",
       [("A", "Thanks for calling. What can we help with?"), ("C", "We want to buy our first home."), ("A", "What price are you looking at?"), ("C", "The house is $520,000."), ("A", "And how much would you borrow?"),
        ("C", "We need a loan of $468,000."), ("A", "Monthly household income before tax?"), ("C", "We make $11,200 a month."), ("A", "Other monthly debt payments?"), ("C", "Our debts are about $640 a month."), ("A", "When should someone call?"), ("C", "Call me tomorrow after 5.")],
       purpose="purchase", value=520000, loan=468000, income=11200, debts=640),
    _c("buy-2", "Caller corrects the price",
       [("A", "How can we help?"), ("C", "I'd like to buy a condo."), ("A", "What is the price?"), ("C", "The price is $390,000."), ("A", "Loan amount?"), ("C", "A loan of $312,000."),
        ("C", "Sorry, I had the old listing. The price is now $375,000."), ("A", "Income?"), ("C", "I make $8,100 a month."), ("A", "Debts?"), ("C", "My debts are $450 a month.")],
       purpose="purchase", value=375000, loan=312000, income=8100, debts=450),
    _c("refi-1", "Refinance to lower the payment",
       [("A", "How can we help?"), ("C", "I want to refinance."), ("A", "What is the home worth today?"), ("C", "The home is worth about 610k."), ("A", "What do you still owe?"), ("C", "I owe $402,500 on the loan."),
        ("A", "Income?"), ("C", "I make $13,000 a month."), ("A", "Debts?"), ("C", "My other debts are $1,150 a month.")],
       purpose="refinance", value=610000, loan=402500, income=13000, debts=1150),
    _c("refi-2", "Income stated, then updated",
       [("A", "How can we help?"), ("C", "Looking to refinance my house."), ("A", "Home value?"), ("C", "It is worth $450,000."), ("A", "Balance?"), ("C", "I owe $290,000."),
        ("A", "Income?"), ("C", "I make $9,500 a month."), ("C", "Actually my hours were cut. I make $7,900 a month now."), ("A", "Debts?"), ("C", "Debts run $900 a month.")],
       purpose="refinance", value=450000, loan=290000, income=7900, debts=900),
    _c("rev-1", "Reverse mortgage question",
       [("A", "How can we help?"), ("C", "I'm asking about a reverse mortgage."), ("A", "How old is the youngest borrower?"), ("C", "I am 71 years old."), ("A", "What is the home worth?"), ("C", "The house is worth $580,000."),
        ("A", "Any balance on it?"), ("C", "I owe $85,000."), ("A", "Monthly income?"), ("C", "I get $3,400 a month from my pension."), ("C", "My debts are $200 a month.")],
       purpose="reverse", value=580000, loan=85000, income=3400, debts=200, age=71),
    _c("rev-2", "Reverse mortgage, too young",
       [("A", "How can we help?"), ("C", "Can we do a reverse mortgage?"), ("A", "Age of the youngest borrower?"), ("C", "My wife is 58 years old, the youngest of us."), ("A", "Home value?"), ("C", "The home is worth $430,000."),
        ("C", "We owe $120,000."), ("C", "We make $5,200 a month."), ("C", "Debts are $380 a month.")],
       purpose="reverse", value=430000, loan=120000, income=5200, debts=380, age=58),
    _c("thin-1", "Caller gives little",
       [("A", "How can we help?"), ("C", "I might buy something next spring."), ("A", "Any price range?"), ("C", "Maybe around $300,000 for the house price."), ("A", "Income?"), ("C", "I'd rather talk to a person about that.")],
       purpose="purchase", value=300000),
]
BY_ID = {c["id"]: c for c in CALLS}

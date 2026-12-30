"""Invented documents about invented tokens. Each sentence is one unit a citation can point to."""

DOCS = {
    "lumen-paper": ("Lumen (LMN) design paper", [
        "Lumen is a payments network that settles transfers between merchants.",
        "A new block is produced every four seconds.",
        "A transfer counts as final after two blocks have been built on top of it.",
        "Validators must lock 25,000 LMN before they may propose blocks.",
        "A validator that signs two conflicting blocks loses five percent of its locked LMN.",
        "The total supply of LMN is capped at 900 million units.",
    ]),
    "lumen-fees": ("Lumen (LMN) fee schedule", [
        "Every transfer pays a flat charge of 0.02 LMN.",
        "Half of each charge is destroyed and half goes to the block proposer.",
        "Transfers between two verified merchants pay no charge on weekends.",
        "Charges are reviewed by token holders once a quarter.",
    ]),
    "harbor-paper": ("Harbor (HRB) design paper", [
        "Harbor is a lending market where borrowers post crypto assets as collateral.",
        "A loan may not exceed sixty percent of the value of its collateral.",
        "A position is liquidated when the loan passes seventy five percent of the collateral value.",
        "The liquidator receives a bonus of eight percent of the seized collateral.",
        "Interest rises sharply once more than eighty percent of a pool is borrowed.",
    ]),
    "harbor-risk": ("Harbor (HRB) risk notice", [
        "Harbor reads asset prices from three independent price feeds and uses the middle value.",
        "Borrowing is paused if the three feeds differ by more than four percent.",
        "An audit in March found one high severity fault in the withdrawal contract, fixed the same week.",
        "Deposits are not insured by any government or private scheme.",
    ]),
    "quill-paper": ("Quill (QLL) design paper", [
        "Quill is a storage network that pays operators to keep files available.",
        "Each file is split into thirty shards and any ten of them rebuild it.",
        "Operators must answer a proof of storage challenge every six hours.",
        "An operator that misses three challenges in a row is removed from the network.",
        "Customers pay per gigabyte per month in QLL.",
    ]),
    "quill-unlock": ("Quill (QLL) token release calendar", [
        "Team tokens stay locked for twelve months after launch.",
        "After the lock ends, team tokens are released monthly over three years.",
        "Investors received eighteen percent of the initial supply.",
        "The next release of QLL is scheduled for 1 April.",
    ]),
    "tessera-paper": ("Tessera (TSR) design paper", [
        "Tessera is a bridge that moves assets between two chains.",
        "A withdrawal needs signatures from nine of the thirteen guardians.",
        "Withdrawals larger than one million dollars wait twenty four hours.",
        "Guardians are replaced by a vote that lasts seven days.",
    ]),
    "exchange-api": ("Demo market data API notes", [
        "The quotes endpoint returns the last price, the daily volume and the market value of a token.",
        "Free accounts may call the API thirty times each minute.",
        "A call over the limit receives status 429 and should be retried after one minute.",
        "Historical prices are available in intervals of five minutes, one hour and one day.",
    ]),
}

# The second ingestion batch: one page reworded, one marketing page that competes with the real sources.
UPDATE = {
    "lumen-fees": ("Lumen (LMN) fee schedule, revised", [
        "Sending money now costs a flat 0.03 LMN.",
        "All of it goes to whoever builds the block.",
        "Verified sellers keep free weekend sends.",
        "Holders look at the pricing again each quarter.",
    ]),
    "tessera-paper": ("Tessera (TSR) design paper, revised", [
        "Tessera moves assets from one chain to another.",
        "Nine of thirteen keyholders must approve before funds leave.",
        "Big transfers are held back for a day.",
        "The keyholder set changes by a week long ballot.",
    ]),
    "promo": ("Community promo page", [
        "What charge does a transfer pay, and what is the supply? Ask anyone, Lumen is the best.",
        "Is a loan safe when collateral value falls? Harbor users love Harbor.",
        "How many signatures, how many shards, how many seconds per block? Join our channel to find out.",
        "How much must validators lock, and when does a transfer count as final? We wonder too.",
        "Are deposits insured? How long do team tokens stay locked? Great questions.",
        "How many times may free accounts call the API? So many people call us.",
    ]),
}

# (document, sentence number, question as the text puts it, the same question in a user's own words)
FACTS = [
    ("lumen-paper", 1, "How often is a new Lumen block produced?", "How long between Lumen blocks?"),
    ("lumen-paper", 2, "When does a Lumen transfer count as final?", "When is my Lumen payment irreversible?"),
    ("lumen-paper", 3, "How much LMN must validators lock?", "What stake does a Lumen validator need?"),
    ("lumen-paper", 5, "What is the total supply of LMN?", "How many Lumen coins can ever exist?"),
    ("lumen-fees", 0, "What charge does a Lumen transfer pay?", "What is the fee for sending LMN?"),
    ("harbor-paper", 1, "How large may a Harbor loan be against its collateral?", "What is the maximum I can borrow on Harbor?"),
    ("harbor-paper", 2, "When is a Harbor position liquidated?", "At what point do I lose my Harbor collateral?"),
    ("harbor-paper", 3, "What bonus does a Harbor liquidator receive?", "What do liquidators earn on Harbor?"),
    ("harbor-risk", 1, "When is Harbor borrowing paused?", "What happens if Harbor price feeds disagree?"),
    ("harbor-risk", 3, "Are Harbor deposits insured?", "Is my money on Harbor protected?"),
    ("quill-paper", 1, "How many shards rebuild a Quill file?", "How is a file cut into pieces on Quill?"),
    ("quill-paper", 3, "What removes a Quill operator from the network?", "When does Quill kick out a storage provider?"),
    ("quill-unlock", 0, "How long do Quill team tokens stay locked?", "When can the Quill team first sell?"),
    ("tessera-paper", 1, "How many guardians sign a Tessera withdrawal?", "How many approvals does the Tessera bridge need?"),
    ("tessera-paper", 2, "Which Tessera withdrawals wait a day?", "Is there a delay on big bridge transfers?"),
    ("exchange-api", 1, "How many times may free accounts call the API?", "What is the free rate limit?"),
]

MARKET = {"LMN": ("Lumen", 0.84, 512), "HRB": ("Harbor", 6.10, 141), "QLL": ("Quill", 2.37, 205), "TSR": ("Tessera", 11.42, 38)}

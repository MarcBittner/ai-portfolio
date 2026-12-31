"""Small word lists the rules need. The large list of ordinary words is data/words.txt."""


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


# Ordinary English words that people are also called.
NAME_WORDS = _words(
    "amber angel april art ash aspen august autumn baker bay bear bell bill birch blaze bliss blue"
    " bloom brook"
    " buck cade carol cash charity chase chip clay cliff colt constance cook coral crew cruz dale dawn dean"
    " destiny dot drew duke dune earl eve faith fern finch fisher flint fox frank gale gay gene ginger glen"
    " grace grant gray guy harmony harper hart haven hawk hazel heath heather holly honey honor hope hunter"
    " iris ivy jade jasmine jay jet joy journey judge june justice king kit lake lane lark laurel love lux"
    " major mark marshal mason maverick max may meadow melody mercy merit miles mills misty noble north ocean"
    " olive page pat pearl penny pepper phoenix piper pip precious prince queen rain raven ray reed ridge"
    " river rob robin rocky rose royal ruby rue sage saint sandy savannah sky sonny sparrow star sterling"
    " stone storm sue summer sunny sunshine tanner temple treasure true trinity victor violet wade walker"
    " will willow winter wolf wren young"
)

# A name-word at the start of a sentence is a person when one of these follows it.
VERBS_AFTER_NAME = _words(
    "and can cannot cant can't could is isn't isnt has hasn't hasnt had was wasn't wasnt keeps says said"
    " does doesn't doesnt did didn't didnt finished read reads gets got needs logs logged joined"
    " moved started"
    " tried lost will won't wont also just really still never always now"
)

# Chat spellings and product words that are not names.
EXTRA_WORDS = _words(
    "pls plz thx thru tho u ur cant doesnt dont isnt wont didnt hasnt wasnt im ive hiya lol asap ok okay"
    " ipad ipads wifi bluetooth login logins logout email emails app apps online offline signup chromebook"
    " chromebooks childs olds dashboard dashboards username admin eg ie etc mins hrs"
)

# Words that carry a capital letter in the middle of a sentence without being a name.
CAPITAL_WORDS = _words(
    "i i'm i've i'll i'd monday tuesday wednesday thursday friday saturday sunday mondays tuesdays"
    " wednesdays thursdays fridays saturdays sundays january february march"
    " july september october november december english spanish french maths math year grade level room"
    " key stage mr mrs ms miss mx dr sir madam dear hi hello hey thanks thank regards best support team"
    " reading christmas easter deputy head teacher learning kindergarten ferpa bluetooth ipad ipads"
    " chromebook chromebooks wifi internet american british yes no please good morning afternoon"
)

# A single capital letter after one of these is a label, not an initial.
LABEL_WORDS = _words("level grade group class room year set stage band unit part plan option team")

CLOSINGS = _words(
    "thanks thank you regards kind best wishes many warm sincerely cheers yours faithfully all the"
)

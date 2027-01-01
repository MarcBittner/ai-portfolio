"""60 made-up calls to made-up clinics, each a scripted clinic that the agent's actions steer.

Every part carries its true kind here, written before any classifier. In speech, "|" is a
0.7 s pause and "||" a 1.6 s pause. The first 30 calls are for building the rules, the last
30 are set aside.
"""

from dataclasses import dataclass

# What each part truly is. A call screener is a machine waiting for an answer, counted with menus.
KINDS = ("menu", "hold", "voicemail", "person")


@dataclass(frozen=True)
class Part:
    type: str  # ring, menu, screener, hold, voicemail, person
    say: str = ""
    seconds: float = 0.0
    announce: tuple = ()  # (seconds into the music, words)
    key: str = ""  # the menu key that leads on
    beep: bool = True
    patience: float = 0.0  # silence a person bears before "Hello?", and again before hanging up
    silent: float = 0.0  # seconds a person says nothing after picking up
    transfer: bool = False

    @property
    def kind(self):
        return {"ring": None, "screener": "menu"}.get(self.type, self.type)


def ring(seconds=3.0):
    return Part("ring", seconds=seconds)


def menu(say, key="3"):
    return Part("menu", say, key=key)


def screener(say):
    return Part("screener", say)


def hold(seconds, *announce):
    return Part("hold", seconds=seconds, announce=announce)


def voicemail(say, beep=True):
    return Part("voicemail", say, beep=beep)


def person(say, patience=4.0, silent=0.0, transfer=False):
    return Part("person", say, patience=patience, silent=silent, transfer=transfer)


@dataclass(frozen=True)
class Call:
    number: int
    clinic: str
    title: str
    trap: str
    parts: tuple

    @property
    def split(self):
        return "build" if self.number <= 30 else "set aside"


TRAPS = {
    "announce": "A recorded voice speaks over the hold music",
    "own_voice": "The receptionist's own voice is on the voicemail",
    "warm_menu": "A phone menu that sounds like a person",
    "transfer": "Hold, music, then a different person",
    "screener": "A call screener asks who is calling",
    "silent": "A person who says nothing at first",
    "closed": "The office is closed",
    "": "No trap",
}


def _build(rows):
    return tuple(Call(n, clinic, title, trap, tuple(parts)) for n, (clinic, title, trap, *parts) in enumerate(rows, 1))


_STAY = "Please stay on the line."
_BUSY = "All of our staff are busy. | Your call is important to us."
_NEXT = "You are next in line. | Thank you for holding."

CALLS = _build([
    # ---- build: 1 to 30
    ("Larkfield Clinic", "Voicemail in the receptionist's voice", "own_voice", ring(),
     voicemail("Hi, this is Dana at Larkfield Clinic. | I'm away from my desk right now, | "
               "so please leave a message after the beep.")),
    ("Brookmere Family Practice", "Menu, hold, a person", "", ring(),
     menu("Thank you for calling Brookmere Family Practice. | For appointments, press 1. | For billing, press 2. | "
          "For medical records, press 3."),
     hold(9, (3.0, _STAY)), person("Records, | this is Priya.", 4.0)),
    ("Cedar Hollow Medical", "A friendly menu", "warm_menu", ring(),
     menu("Hi there! || I'm so glad you called Cedar Hollow. || How can I help you today? | "
          "For records, press 4.", "4"),
     person("Records desk, Tom speaking.", 3.5)),
    ("Northgate Pediatrics", "Music with a voice on top", "announce", ring(),
     hold(14, (2.0, _BUSY), (9.0, _STAY)), person("Northgate Pediatrics, | how can I help you?", 4.5)),
    ("Fenwick Internal Medicine", "Transferred to someone else", "transfer", ring(),
     person("Fenwick front desk, this is Lou.", 4.0, transfer=True), hold(8), person("Records. | Marta here.", 3.0)),
    ("Alder Street Clinic", "Screener before the desk", "screener", ring(),
     screener("Hi, | you've reached call screening. | Please say your name and why you're calling."),
     hold(5), person("Yes, hello, this is Nina.", 3.5)),
    ("Quarry Road Health", "Person is silent at first", "silent", ring(),
     person("Hello?", 3.5, silent=3.0)),
    ("Willow Bend Cardiology", "Closed for the night", "closed", ring(),
     voicemail("Thank you for calling Willow Bend Cardiology. | Our office is now closed. | "
               "Our hours are eight to five, Monday to Friday. | Please leave a message after the tone.")),
    ("Harbor Point Orthopedics", "Person answers quickly", "", ring(),
     person("Harbor Point, | records.", 2.5)),
    ("Stonebridge Dermatology", "Long greeting in one breath", "", ring(),
     person("Good morning thank you for calling Stonebridge Dermatology this is Avery how can I help you today?", 4.0)),
    ("Maple Court Medical", "Mailbox with no beep", "", ring(),
     voicemail("You have reached the records line at Maple Court. | We cannot take your call. | "
               "Please leave a message.", beep=False)),
    ("Ridgeline Family Care", "Menu then voicemail", "", ring(),
     menu("You have reached Ridgeline Family Care. | Please listen carefully, as our options have changed. | "
          "For medical records, press 2.", "2"),
     voicemail("The records team is unable to answer. | Please leave a message after the beep.")),
    ("Elm Park Clinic", "Hello, then a pause", "silent", ring(),
     person("Hello? || Elm Park Clinic.", 4.0, silent=1.0)),
    ("Lakeshore Neurology", "Recorded voice, then a person", "announce", ring(),
     hold(12, (1.0, "Thank you for waiting. | A member of our team will be with you shortly.")),
     person("This is Jo in records.", 3.0)),
    ("Granite Hill Practice", "Own voice, short pauses", "own_voice", ring(),
     voicemail("Hello. || You've got Sam at Granite Hill. || I can't take your call, | so leave a message.")),
    ("Poplar Avenue Health", "Screener that is brief", "screener", ring(),
     screener("Who is calling, | please?"), person("Poplar records.", 4.0)),
    ("Birchwood Women's Health", "Menu that greets by name", "warm_menu", ring(),
     menu("Hello, and welcome to Birchwood! | This is your virtual front desk. || "
          "For records, say or press 5.", "5"),
     hold(8, (2.0, _NEXT)), person("Hi, this is Keisha.", 3.5)),
    ("Sandpiper Urgent Care", "Transferred after a busy hello", "transfer", ring(),
     person("Sandpiper, one second.", 5.0, transfer=True), hold(10, (4.0, _STAY)),
     person("Medical records, | Ben speaking.", 3.0)),
    ("Orchard Lane Clinic", "Closed for a holiday", "closed", ring(),
     voicemail("We are closed for the holiday. || If this is an emergency, hang up and dial emergency services. | "
               "Otherwise leave a message after the tone.")),
    ("Foxglove Medical Group", "Menu, menu, person", "", ring(),
     menu("For English, press 1.", "1"), menu("For appointments, press 1. | For records, press 2.", "2"),
     person("Foxglove records, this is Ray.", 4.0)),
    ("Kestrel Oncology", "Busy receptionist", "", ring(),
     person("Kestrel, what is it?", 2.0)),
    ("Juniper Valley Health", "Quiet pick-up, slow hello", "silent", ring(),
     person("Um, | Juniper Valley.", 3.0, silent=4.5)),
    ("Clearwater Pulmonary", "Announcements and no music gap", "announce", ring(),
     hold(16, (0.5, _BUSY), (6.0, _NEXT), (12.0, _STAY)), person("Clearwater, Alex speaking.", 4.0)),
    ("Hawthorn Endocrine", "Own voice, chatty", "own_voice", ring(),
     voicemail("Hi there, | this is Morgan speaking, | how are you? || Sorry I missed you. | "
               "Leave a message after the beep.")),
    ("Sycamore Street Practice", "Menu reading slowly", "", ring(),
     menu("Thank you for calling. || Please choose from the following options. || For records, press 6.", "6"),
     person("Sycamore Street, records desk.", 3.0)),
    ("Bluestem Medical", "Transfer without music announcement", "transfer", ring(),
     menu("For the front desk, press 0.", "0"), person("Front desk.", 3.5, transfer=True),
     hold(7), person("Records, | this is Dee.", 2.5)),
    ("Amberly Rheumatology", "Screener, then hold", "screener", ring(),
     screener("Before I connect you, | may I ask who is calling?"), hold(9, (3.0, _STAY)),
     person("Amberly, this is Chris.", 4.0)),
    ("Pinecrest Kidney Center", "Person says very little", "", ring(),
     person("Yeah?", 4.0)),
    ("Meadowlark Clinic", "Warm recording with no options yet", "warm_menu", ring(),
     menu("Hi, thanks for calling Meadowlark. || We're happy to help you. || "
          "If you're calling about records, press 7.", "7"),
     person("Meadowlark, Robin speaking.", 3.0)),
    ("Ironwood Surgery Center", "Closed at lunch", "closed", ring(),
     voicemail("Ironwood is closed for lunch. | Please call back after one, | or leave a message after the tone.")),
    # ---- set aside: 31 to 60
    ("Saltmarsh Clinic", "Own voice, cheerful", "own_voice", ring(),
     voicemail("Hey, it's Taylor at Saltmarsh! || You know what to do, | leave a message after the beep.")),
    ("Copperfield Family Medicine", "Menu, hold, person", "", ring(),
     menu("You've reached Copperfield Family Medicine. | For nurses, press 1. | For records, press 2.", "2"),
     hold(11, (4.0, _BUSY)), person("Copperfield records, Lee speaking.", 3.5)),
    ("Thistledown Pediatrics", "A menu with a name", "warm_menu", ring(),
     menu("Hi, this is Sunny, your automated helper. || What can I do for you? | Press 3 for records."),
     person("Thistledown, records.", 4.0)),
    ("Wrenfield Medical", "Long hold with voices", "announce", ring(),
     hold(18, (3.0, _STAY), (10.0, "Did you know you can request forms online? | Visit our website.")),
     person("Wrenfield, this is Pat.", 2.5)),
    ("Marigold Health Partners", "Two people, one hold", "transfer", ring(),
     person("Marigold, how can I help?", 3.0, transfer=True), hold(12, (5.0, _NEXT)),
     person("Hello, records.", 4.0)),
    ("Lantern Hill Practice", "Call screener", "screener", ring(),
     screener("This call is being screened. | State your name and the reason for your call."),
     person("Okay, Lantern Hill here.", 3.0)),
    ("Riverbend Orthopedics", "Breathing on the line first", "silent", ring(),
     person("Riverbend, | Casey.", 5.0, silent=2.5)),
    ("Oakhurst Cardiology", "Closed over the weekend", "closed", ring(),
     voicemail("You have reached Oakhurst Cardiology after hours. | The office is closed until Monday. | "
               "Leave a message after the tone.")),
    ("Silver Fir Clinic", "Quick person", "", ring(), person("Silver Fir.", 2.0)),
    ("Cobblestone Medical", "Talkative person", "", ring(),
     person("Cobblestone Medical good afternoon you're speaking with Jamie in the records office how may I help?", 3.5)),
    ("Hazelton Gastroenterology", "Mailbox, no beep, slow", "", ring(),
     voicemail("Records mailbox. || Please leave your name and number || and we will call you back.", beep=False)),
    ("Starling Dermatology", "Menu then a person", "", ring(),
     menu("Main menu. | To request records, press 8.", "8"), person("This is Quinn.", 4.0)),
    ("Bramble Court Health", "Slow hello", "silent", ring(),
     person("Hello. || Hello, this is Bramble Court.", 3.0, silent=2.0)),
    ("Westbrook Allergy", "Recording, no music break", "announce", ring(),
     hold(13, (0.2, "Please hold while we connect your call.")), person("Westbrook, | Drew speaking.", 4.5)),
    ("Heron Bay Practice", "Own voice, short", "own_voice", ring(),
     voicemail("Heron Bay, Frankie here. || I'm not available, | leave a message.")),
    ("Tamarack Clinic", "Screener with manners", "screener", ring(),
     screener("Hello. || May I ask who is calling, and what about?"), hold(6), person("Tamarack records.", 3.5)),
    ("Primrose Women's Clinic", "Welcome that sounds live", "warm_menu", ring(),
     menu("Good morning! || You're speaking with the Primrose assistant. || To reach records, press 2.", "2"),
     hold(7, (2.0, _STAY)), person("Primrose, Nat speaking.", 3.0)),
    ("Buckeye Lane Medical", "Hand-off to records", "transfer", ring(),
     person("Buckeye Lane, this is Rory.", 4.5, transfer=True), hold(6), person("Yes, records here.", 3.0)),
    ("Dunmore Urology", "Closed early", "closed", ring(),
     voicemail("Dunmore Urology closed early today. || Please leave a message after the beep.")),
    ("Finch Street Health", "Menu, hold, voicemail", "", ring(),
     menu("For billing, press 1. | For records, press 4.", "4"), hold(8, (3.0, _STAY)),
     voicemail("This is the records voicemail. | Please leave a message after the tone.")),
    ("Garnet Valley Clinic", "Short-tempered desk", "", ring(), person("Garnet Valley.", 1.8)),
    ("Ashford Family Practice", "Music, no voice", "", ring(), hold(15), person("Ashford, Sasha speaking.", 4.0)),
    ("Periwinkle Medical", "Greeting with pauses", "", ring(),
     person("Thank you for calling. || Periwinkle Medical. || This is Ellis.", 3.5)),
    ("Holloway Heart Group", "Own voice with office name first", "own_voice", ring(),
     voicemail("Thank you for calling Holloway, | this is Jordan. || I can't come to the phone, | "
               "please leave a message after the tone.")),
    ("Nettlebrook Practice", "Voice over music, twice", "announce", ring(),
     hold(15, (1.5, _NEXT), (8.0, _BUSY)), person("Nettlebrook, | how can I help you?", 3.0)),
    ("Sorrel Hill Clinic", "Screener that asks twice as long", "screener", ring(),
     screener("Hi. | I'm screening calls for this office. | Who is calling, and what is it regarding?"),
     person("Sorrel Hill, Kim here.", 4.0)),
    ("Larchmont Eye Center", "Cheery menu", "warm_menu", ring(),
     menu("Hey there, and thanks so much for calling Larchmont! || We love hearing from you. || "
          "Records are option 9, so press 9.", "9"),
     person("Larchmont records.", 3.5)),
    ("Coral Ridge Health", "Transfer to a mailbox", "transfer", ring(),
     person("Coral Ridge, one moment.", 4.0, transfer=True), hold(9),
     voicemail("You've reached Max in records. | I'm away from my desk. | Leave a message after the beep.")),
    ("Yarrow Medical", "Nobody speaks for a while", "silent", ring(), person("Yarrow. | Go ahead.", 4.0, silent=5.0)),
    ("Mosswood Clinic", "Closed, no beep", "closed", ring(),
     voicemail("Mosswood is closed. | Leave a message and we will call you back.", beep=False)),
])

BY_NUMBER = {c.number: c for c in CALLS}

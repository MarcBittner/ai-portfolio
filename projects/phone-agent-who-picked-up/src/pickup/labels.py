"""Plain words for what the state file names."""

STATES = {
    "listening": "Listening", "menu": "In a phone menu", "press_key": "Pressing a key",
    "screener": "Answering a screener", "on_hold": "On hold", "voicemail": "At a voicemail",
    "leave_message": "Leaving a message", "confirm_clinic": "Asking: is this the clinic?",
    "request_records": "Asking for the records", "message_left": "Message left", "reached": "Records asked for",
    "failed": "Failed",
}
EVENTS = {
    "heard.menu": "hears a menu", "heard.screener": "hears a screener", "heard.hold": "hears hold",
    "heard.voicemail": "hears a voicemail", "heard.person": "hears a person", "line.hangup": "the line is cut",
    "heard.option": "hears which key is for records", "sent.key": "key sent", "sent.words": "done speaking",
    "heard.beep": "hears the beep", "heard.greeting_end": "greeting is over", "heard.yes": "they say yes",
    "heard.accepted": "they agree to send",
}
STEPS = {
    "do.listen": "listen", "do.wait_for_option": "wait for the key for records", "do.press_key": "press the key",
    "do.say_who": "say who is calling", "do.keep_quiet": "keep quiet", "do.wait_for_beep": "wait for the beep",
    "do.leave_message": "leave a message", "do.ask_if_clinic": "ask whether this is the clinic",
    "do.ask_for_records": "ask for the records",
}
KINDS = {"menu": "phone menu", "hold": "hold", "voicemail": "voicemail", "person": "person", None: "not sure"}
PARTS = {"ring": "ringing", "menu": "phone menu", "screener": "call screener", "hold": "hold",
         "voicemail": "voicemail", "person": "person"}

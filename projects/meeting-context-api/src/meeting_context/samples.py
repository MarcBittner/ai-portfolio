"""Invented conversations from a team building a wearable recorder."""

STANDUP = """00:00:04 Maya Chen: Quick sync. Battery drain is the thing blocking the pilot.
00:00:19 Leo Park: Overnight tests show the radio waking every two seconds. That is most of the drain.
00:00:41 Maya Chen: Should we drop live streaming altogether?
00:00:58 Priya Nair: I think we should keep it, pilot users asked for it twice.
00:01:20 Leo Park: Middle option is batching uploads every five minutes.
00:01:37 Maya Chen: Okay, let's go with five minute batches and keep live streaming behind a setting.
00:01:52 Leo Park: I'll change the firmware upload schedule by Thursday.
00:02:10 Priya Nair: I will add the live streaming toggle to the companion app by Friday.
00:02:31 Maya Chen: Consent next. We agreed the light stays on whenever the microphone is recording.
00:02:49 Priya Nair: What if we let people turn the light off in settings?
00:03:02 Maya Chen: We are not shipping a way to record without the light.
00:03:15 Maya Chen: Leo, can you send the pilot group a note about the battery fix tomorrow?
00:03:24 Leo Park: Sure. I'll be honest, I still want a bigger battery.
00:03:33 Priya Nair: Maybe I'll look at the enclosure again at some point."""

CUSTOMER = """Dana Ruiz: Thanks for trying the device in your site meetings. What got in the way?
Omar Haddad: The summaries are good but I can't tell who promised what.
Dana Ruiz: So the owner and the source sentence matter more than the summary.
Omar Haddad: Exactly. You can reach me at omar@example.com or 415-555-0134 with the next build.
Dana Ruiz: Decision: owner and source line ship before any new summary styles.
Omar Haddad: Also my colleague Nora wants an export to our task tracker.
Dana Ruiz: I'll write up the export request for the team by Monday.
Omar Haddad: I will send you two recordings where it got the speaker wrong.
Dana Ruiz: Can we revisit pricing after the pilot? We haven't decided on it."""

BRAINSTORM = """Kai Brooks: What should the second device be?
Zoe Lin: Maybe a desk puck for meeting rooms.
Kai Brooks: Or a clip for field technicians. Not sure which market is bigger.
Zoe Lin: I think we should talk to more people first.
Kai Brooks: Could we build both prototypes on the same board?
Zoe Lin: Possibly. We might know more after the pilot."""

SAMPLES = [
    {"id": "standup", "title": "Hardware stand-up", "transcript": STANDUP},
    {"id": "customer", "title": "Pilot customer call", "transcript": CUSTOMER},
    {"id": "brainstorm", "title": "Brainstorm with no decision", "transcript": BRAINSTORM},
]

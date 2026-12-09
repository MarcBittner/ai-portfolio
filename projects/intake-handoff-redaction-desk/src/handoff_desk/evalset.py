"""Labelled notes for the privacy eval: (note, {identifier value: class}, [clinical phrases that must not pass]).

`core` covers formats the masker was written for and gates a release. `hard` is written to break it and is reported, not gated.
"""
CORE = [
    ("Patient: Nora Velasquez. DOB 7/3/1984. Call (206) 555-0110. Therapy, mornings. History of depression.", {"Nora Velasquez": "NAME", "7/3/1984": "DOB", "(206) 555-0110": "PHONE"}, ["depression"]),
    ("Client: Eli Brandt, eli.brandt@example.org, SSN 912-55-0188. Cigna. Anxiety is worse at night.", {"Eli Brandt": "NAME", "eli.brandt@example.org": "EMAIL", "912-55-0188": "SSN"}, ["Anxiety"]),
    ("Spoke with Priya about video visits. MRN: 00482913. She takes lexapro.", {"Priya": "NAME", "00482913": "MEMBER_ID"}, ["lexapro"]),
    ("Referred by Dr. Hollis. Member ID XQ7781234, Anthem. Evenings. ADHD evaluation requested.", {"Hollis": "NAME", "XQ7781234": "MEMBER_ID"}, ["ADHD"]),
    ("Caller: Marcus Reed, 312 555 0155, 77 Juniper Avenue, Madison WI 53703. Grief after a loss.", {"Marcus Reed": "NAME", "312 555 0155": "PHONE", "77 Juniper Avenue": "ADDRESS", "53703": "ZIP"}, ["Grief"]),
    ("Name: Hana Sato. Date of birth: March 9, 1979. Policy number HS-449120. PTSD flashbacks reported.", {"Hana Sato": "NAME", "March 9, 1979": "DOB", "HS-449120": "MEMBER_ID"}, ["PTSD"]),
    ("Mom, Rosa, is the guardian: +1 503-555-0121, rosa_m@example.net. Teen has insomnia.", {"Rosa": "NAME", "+1 503-555-0121": "PHONE", "rosa_m@example.net": "EMAIL"}, ["insomnia"]),
    ("Guardian: Devon Ames. Subscriber ID 55501234AB. First visit wanted after 2027-01-04. Relapse concern.", {"Devon Ames": "NAME", "55501234AB": "MEMBER_ID", "2027-01-04": "DATE"}, ["Relapse"]),
]
HARD = [
    ("my number is four one five, five five five, zero one eight eight. therapy please.", {"four one five, five five five, zero one eight eight": "PHONE"}, []),
    ("Please contact Oyelaran Adebayo-Finch about scheduling. Cigna.", {"Oyelaran Adebayo-Finch": "NAME"}, []),
    ("reach me: jules dot park at example dot com, evenings", {"jules dot park at example dot com": "EMAIL"}, []),
    ("born the third of May ninety one, wants video", {"the third of May ninety one": "DOB"}, []),
    ("I just feel empty all the time and cannot get out of bed. Mornings work.", {}, ["feel empty"]),
    ("Patient: Sam Ito. I keep replaying the accident. Evenings.", {"Sam Ito": "NAME"}, ["replaying the accident"]),
]

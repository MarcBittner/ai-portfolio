PROFILE = {
    "first_name": "Ada", "last_name": "Rivera", "full_name": "Ada Rivera",
    "email": "ada.rivera@example.com", "phone": "+1 213 555 0142",
    "city": "Los Angeles", "country": "United States", "linkedin": "https://linkedin.com/in/ada-rivera",
    "website": "https://ada.example.dev", "work_auth": "Yes", "sponsorship": "No",
    "salary": "165000", "start_date": "Immediately",
}

F = lambda id_, label="", name="", placeholder="", aria="", autocomplete="", type_="text", options=None: {  # noqa: E731
    "id": id_, "label": label, "name": name, "placeholder": placeholder, "aria": aria,
    "autocomplete": autocomplete, "type": type_, "options": options or [],
}

FORMS = {
    "plain": {"title": "Plain careers form", "fields": [
        F("a1", "First name", "first_name"), F("a2", "Last name", "last_name"),
        F("a3", "Email", "email", type_="email"), F("a4", "Phone", "phone", type_="tel"),
        F("a5", "LinkedIn URL", "linkedin"),
    ]},
    "terse": {"title": "Terse labels, no names", "fields": [
        F("b1", "Legal name", "q_1"), F("b2", "E-mail address", "q_2", type_="email"),
        F("b3", "Tel", "q_3", type_="tel"), F("b4", "Where are you based?", "q_4"),
        F("b5", "Profile link", "q_5", placeholder="https://linkedin.com/in/..."),
        F("b6", "Current city", "q_6"),
    ]},
    "split": {"title": "Placeholder-only and select fields", "fields": [
        F("c1", "", "f1", placeholder="Given name"), F("c2", "", "f2", placeholder="Family name"),
        F("c3", "Country of residence", "c", type_="select", options=["USA", "Canada", "Mexico", "Other"]),
        F("c4", "Are you legally authorized to work in the US?", "wa", type_="select", options=["Yes", "No"]),
        F("c5", "Will you now or in the future require sponsorship?", "sp", type_="select", options=["Yes", "No"]),
        F("c6", "Mobile number", "m", type_="tel"),
    ]},
    "tricky": {"title": "Ambiguous and hidden-meaning fields", "fields": [
        F("d1", "Name", "n"), F("d2", "Company name", "co"), F("d3", "Referrer name", "ref"),
        F("d4", "Desired compensation (USD)", "comp"), F("d5", "Earliest start", "es"),
        F("d6", "", "x9", aria="Personal website"), F("d7", "Pronouns", "pr"),
        F("d8", "", "email_confirm", autocomplete="email"),
        F("d9", "How did you hear about us?", "src"),
    ]},
}

SYNONYMS = {
    "first_name": ["first name", "given name", "forename"],
    "last_name": ["last name", "family name", "surname"],
    "full_name": ["full name", "legal name", "your name", "name"],
    "email": ["email", "e mail", "email address", "e mail address"],
    "phone": ["phone", "tel", "telephone", "mobile", "mobile number", "phone number", "cell"],
    "city": ["city", "where are you based", "location", "based"],
    "country": ["country", "country of residence"],
    "linkedin": ["linkedin", "linkedin url", "profile link"],
    "website": ["website", "personal website", "portfolio"],
    "work_auth": ["authorized to work", "work authorization", "legally authorized"],
    "sponsorship": ["require sponsorship", "visa sponsorship"],
    "salary": ["desired compensation", "salary expectation", "expected salary"],
    "start_date": ["earliest start", "start date", "available to start"],
}

COUNTRY_ALIASES = {"United States": ["USA", "US", "United States of America"]}

EXPECTED = {
    "plain": {"a1": "first_name", "a2": "last_name", "a3": "email", "a4": "phone", "a5": "linkedin"},
    "terse": {"b1": "full_name", "b2": "email", "b3": "phone", "b4": "city", "b5": "linkedin", "b6": "city"},
    "split": {"c1": "first_name", "c2": "last_name", "c3": "country", "c4": "work_auth",
              "c5": "sponsorship", "c6": "phone"},
    "tricky": {"d1": "full_name", "d2": None, "d3": None, "d4": "salary", "d5": "start_date",
               "d6": "website", "d7": None, "d8": "email", "d9": None},
}

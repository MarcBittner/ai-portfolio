"""Invented cases. Each one is a way this decision goes wrong, or goes right."""

SERVICE = ("service", "Bank data service", "", 0, True)


def _said(channel, who, detail):
    return ("confirmation", channel, "confirmed", who, detail)


CASES = [
    {
        "payee": "Harrow Point Credit Fund II LP",
        "amount": 2_400_000,
        "story": "The fund's controller wrote on Monday: new bank, please send Friday's payment there. "
                 "The first four checks came back with a yes.",
        "account": "US:021000021:4471902268",
        "old_account": "US:011000015:8830017754",
        "signers": ["Dana Okafor", "Miguel Ortega"],
        "channels": [
            ("mail", "Mailbox of Dana Okafor", "", 9999, False),
            ("sig", "Phone number in the email signature", "mail", 3, False),
            ("contract", "Phone number in the signed 2021 agreement", "", 9999, False),
            SERVICE,
        ],
        "checks": [
            _said("mail", "Dana Okafor", "Filled in the payee form through the emailed link."),
            ("deposit", "mail", "full", "", "Test deposit of $0.37 read back correctly."),
            ("letter", "mail", "full", "", "Bank letter names Harrow Point Credit Fund II LP."),
            _said("sig", "Dana Okafor", "Called back. The voice confirmed the last four digits."),
        ],
        "script": {
            "confirmation:contract": [{
                "result": "denied", "speaker": "Miguel Ortega",
                "detail": "\"We have not changed banks. Dana has been locked out of her mail since the weekend.\"",
            }],
            "confirmation:sig": [{"result": "confirmed", "speaker": "Dana Okafor", "detail": "The same voice says yes again."}],
            "name:service": [{"bank_name": "Harrow Point Credit Fund LP"}],
        },
    },
    {
        "payee": "Bellmere Freight Systems, Inc.",
        "amount": 186_000,
        "story": "A carrier moved to a new bank after a merger. The payee filled in the form. The bank data service did not answer.",
        "account": "US:026009593:1190045527",
        "old_account": "US:021000021:7004418830",
        "signers": ["Priya Nair"],
        "channels": [
            ("mail", "Mailbox of Priya Nair", "", 9999, False),
            ("office", "Switchboard number in the vendor contract", "", 9999, False),
            SERVICE,
        ],
        "checks": [
            _said("mail", "Priya Nair", "Filled in the payee form through the emailed link."),
            ("name", "service", "timeout", "", "The service did not answer in time."),
        ],
        "script": {
            "name:service": [{"bank_name": "BELLMERE FREIGHT SYSTEMS INC"}],
            "confirmation:office": [{
                "result": "confirmed", "speaker": "Priya Nair",
                "detail": "The switchboard put us through. She read the account back without being told any of it.",
            }],
        },
    },
    {
        "payee": "Corvane Analytics Ltd",
        "amount": 74_500,
        "story": "Everything is confirmed, but this account number has been seen before.",
        "account": "IBAN:GB82WEST12345698765432",
        "signers": ["Tom Hale"],
        "channels": [
            ("mail", "Mailbox of Tom Hale", "", 9999, False),
            ("mobile", "Mobile number in the vendor contract", "", 9999, False),
            SERVICE,
        ],
        "checks": [
            _said("mail", "Tom Hale", "Filled in the payee form through the emailed link."),
            _said("mobile", "Tom Hale", "Called. Tom Hale read the account back."),
            ("name", "service", "full", "", "The bank returned: CORVANE ANALYTICS LIMITED."),
        ],
        "script": {},
    },
    {
        "payee": "Lindqvist Survey Partners LLP",
        "amount": 51_200,
        "story": "A small partnership. The mailbox was used to change the mobile number last week.",
        "account": "IBAN:GB82WEST12345698765432",
        "signers": ["Eva Lindqvist"],
        "channels": [
            ("mail", "Mailbox of Eva Lindqvist", "", 9999, False),
            ("mobile", "Mobile number changed by email last week", "mail", 7, False),
            SERVICE,
        ],
        "checks": [_said("mail", "Eva Lindqvist", "Filled in the payee form through the emailed link.")],
        "script": {
            "confirmation:mobile": [{"result": "confirmed", "speaker": "Eva Lindqvist", "detail": "The person who picked up said yes."}],
            "name:service": [{"bank_name": "Corvane Analytics Limited"}],
        },
    },
    {
        "payee": "Ostrava Tooling GmbH",
        "amount": 312_000,
        "story": "Proven last week and due for payment today.",
        "account": "IBAN:DE89370400440532013000",
        "signers": ["Jonas Weber"],
        "channels": [
            ("mail", "Mailbox of Jonas Weber", "", 9999, False),
            ("office", "Office number in the supply contract", "", 9999, False),
            SERVICE,
        ],
        "checks": [
            _said("mail", "Jonas Weber", "Filled in the payee form through the emailed link."),
            _said("office", "Jonas Weber", "Called. He read the account back."),
            ("name", "service", "full", "", "The bank returned: OSTRAVA TOOLING GMBH."),
        ],
        "script": {},
    },
]

OWN = """payee, Example Supplies LLC
amount, 250000
account, 021000021, 5550012345
signer, Ann Field
channel, mail, Mailbox of Ann Field
channel, sms, Mobile number changed by email, mail, 12
channel, desk, Front desk number from the contract
channel, bank, Bank data service, service
check, confirmation, mail, confirmed, Ann Field
check, confirmation, sms, confirmed, Ann Field
check, name, bank, Example Supplies LLC
"""

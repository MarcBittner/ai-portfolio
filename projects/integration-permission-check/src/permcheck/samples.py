"""Four made-up automations: the calls their code makes and the permissions they ask for."""

SAMPLES = {
    "invoices": {
        "title": "Files invoices from a mailbox into a shared folder",
        "does": "Reads new mail in the accounts mailbox and saves each attached invoice to a folder.",
        "calls": [
            ("GET /users/{mailbox}/messages", "List the mail in the accounts mailbox"),
            ("GET /users/{mailbox}/messages/{message}/attachments", "Open the attached invoice"),
            ("PUT /drives/{library}/items/{folder}:/{filename}:/content", "Save the file into the folder"),
        ],
        "asks": ["Mail.Read", "Mail.ReadWrite", "Mail.Send", "Sites.ReadWrite.All"],
    },
    "digest": {
        "title": "Emails each person their meetings for tomorrow",
        "does": "Reads meeting times and subjects from a calendar and sends a short list by email.",
        "calls": [
            ("GET /users/{person}/events", "List tomorrow's meetings"),
            ("POST /users/{person}/sendMail", "Send the list"),
        ],
        "asks": ["Calendars.ReadWrite", "Mail.ReadWrite", "Mail.Send"],
    },
    "requests": {
        "title": "Copies web form requests into a team list",
        "does": "Checks a team list for the same request, then adds a row if it is new.",
        "calls": [
            ("GET /sites/{site}/lists/{list}/items", "Look for the same request"),
            ("POST /sites/{site}/lists/{list}/items", "Add the new row"),
        ],
        "asks": ["Sites.ReadWrite.All", "Sites.FullControl.All"],
    },
    "starter": {
        "title": "Sets up a new starter's account",
        "does": "Gives a new person a licence, books their first meeting and welcomes them by email.",
        "calls": [
            ("POST /users/{person}/assignLicense", "Give the person a licence"),
            ("POST /users/{person}/events", "Book the first-day meeting"),
            ("POST /users/{person}/sendMail", "Send the welcome email"),
            ("PUT /users/{person}/mailboxSettings/emailSignature", "Set the person's email signature"),
        ],
        "asks": ["Directory.ReadWrite.All", "User.ReadWrite.All", "Calendars.ReadWrite", "Mail.ReadWrite", "Mail.Send"],
    },
}

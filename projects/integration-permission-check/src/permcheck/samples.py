"""Four made-up automations: the calls their code makes and the permissions they ask for."""

SAMPLES = {
    "invoices": {
        "title": "Files emailed invoices into a folder",
        "does": "Reads new mail sent to the accounts department and saves each attached invoice to a shared folder.",
        "calls": [
            ("GET /users/{mailbox}/messages", "List the mail in the accounts department's mailbox"),
            ("GET /users/{mailbox}/messages/{message}/attachments", "Open the attached invoice"),
            ("PUT /drives/{library}/items/{folder}:/{filename}:/content", "Save the file into the folder"),
        ],
        "asks": ["Mail.Read", "Mail.ReadWrite", "Mail.Send", "Sites.ReadWrite.All"],
    },
    "digest": {
        "title": "Emails people tomorrow's meetings",
        "does": "Reads meeting times and subjects from a calendar and sends a short list by email.",
        "calls": [
            ("GET /users/{person}/events", "List tomorrow's meetings"),
            ("POST /users/{person}/sendMail", "Send the list"),
        ],
        "asks": ["Calendars.ReadWrite", "Mail.ReadWrite", "Mail.Send"],
    },
    "requests": {
        "title": "Adds web requests to a team list",
        "does": "Checks a team list for the same request, then adds a row if it is new.",
        "calls": [
            ("GET /sites/{site}/lists/{list}/items", "Look for the same request"),
            ("POST /sites/{site}/lists/{list}/items", "Add the new row"),
        ],
        "asks": ["Sites.ReadWrite.All", "Sites.FullControl.All"],
    },
    "starter": {
        "title": "Sets up a new hire's account",
        "does": "Gives a new person a license, books their first meeting and welcomes them by email.",
        "calls": [
            ("POST /users/{person}/assignLicense", "Give the person a license"),
            ("POST /users/{person}/events", "Book the first-day meeting"),
            ("POST /users/{person}/sendMail", "Send the welcome email"),
            ("PUT /users/{person}/mailboxSettings/emailSignature", "Set the person's email signature"),
        ],
        "asks": ["Directory.ReadWrite.All", "User.ReadWrite.All", "Calendars.ReadWrite", "Mail.ReadWrite", "Mail.Send"],
    },
}

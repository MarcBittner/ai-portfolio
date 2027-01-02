"""Assumed, not measured. One row per cause: who does it, by when, and what it takes."""

HOUR_DOLLARS = 65
KEY_DOLLARS = 30
ASSUMED = f"Assumed: {HOUR_DOLLARS} dollars for an hour, {KEY_DOLLARS} dollars for a key."

BEFORE, DAY_30, DAY_90 = "before Monday", "by day 30", "by day 90"

# cause: (title, why, fix, owner, when, fixed hours, hours per account, keys per account, links)
USERS = "concept-conditional-access-users-groups"
POLICIES = "concept-conditional-access-policies"
CONDITIONS = "concept-conditional-access-conditions"
SETUP = "policy-all-users-security-info-registration"
BASE = "https://learn.microsoft.com/en-us/entra/identity/conditional-access/"
KEYS_PAGE = "https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access"
PASS_PAGE = "https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-temporary-access-pass"

CAUSES = {
    "emergency": ("Emergency account with no key",
                  "Nobody has set up its second step, so whoever has the password can.",
                  "Register a hardware key for it, then lock the key away.", "identity admin", BEFORE,
                  1.0, 0.5, 1, [KEYS_PAGE, BASE + SETUP]),
    "claimable": ("Never set up a second step",
                  "Whoever signs in first with their password may set up their own phone.",
                  "Set up only at a company site or with a one-time pass from the help desk.",
                  "help desk lead", BEFORE, 0.0, 0.5, 0, [BASE + SETUP, PASS_PAGE, BASE + POLICIES]),
    "away": ("Cannot set up from where they work",
             "Setting up is allowed only at a company site, and they are never at one.",
             "The help desk calls each person and gives a one-time pass. Guests need a visit or a partner agreement.",
             "help desk lead", BEFORE, 0.0, 0.75, 0, [BASE + SETUP, PASS_PAGE]),
    "shared": ("One account shared on many devices",
               "One phone cannot serve them all.",
               "Give each person an own account and a key that works on the shared device.",
               "site manager with identity admin", BEFORE, 2.0, 6.0, 12, [BASE + POLICIES]),
    "program": ("Machines that sign in with a name and password",
                "A machine cannot answer a phone prompt.",
                "Give each one its own identity as an application, or a sending route without a password.",
                "infrastructure lead", BEFORE, 0.0, 4.0, 0, [BASE + CONDITIONS, BASE + USERS]),
    "blocked_method": ("Second step set up, but no longer allowed",
                       "The method they registered does not count any more.",
                       "Register an allowed method with them in person.", "identity admin", BEFORE,
                       0.0, 0.5, 1, [BASE + SETUP]),
    "old_program": ("Old mail program in use",
                    "It cannot ask for a second step, so the rule shuts it out.",
                    "Move them to the current mail app before the rule reaches them.", "help desk lead", DAY_30,
                    0.0, 1.0, 0, [BASE + CONDITIONS]),
    "left_out": ("Left out of the rule",
                 "An exception group, sometimes through a group inside a group, keeps the rule away from them.",
                 "Take them out of the exception group, or write down why they stay.", "identity admin", DAY_30,
                 1.0, 0.25, 0, [BASE + USERS]),
    "unused": ("Not used for 90 days and never set up",
               "A leaver and a seasonal worker look the same here.",
               "Ask HR. Switch off leavers; hold the others with the help desk until they return.",
               "HR with help desk", BEFORE, 1.0, 0.25, 0, [BASE + SETUP]),
    "cannot_tell": ("Not known from these exports",
                    "Missing from the accounts export, under a rule about things the exports do not hold, "
                    "or seen at a site only once or twice.",
                    "Ask the site manager, then take fresh exports. Never count these as fine.",
                    "head of IT with site managers", BEFORE, 1.0, 0.5, 0, [BASE + POLICIES, BASE + USERS]),
}

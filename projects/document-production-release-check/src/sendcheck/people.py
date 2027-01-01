"""The made-up people and places of the made-up matter."""

LAWYER = "Miriam Castellan"
LAWYERS = {"Miriam Castellan": "miriam.castellan@supplier.example"}
OWN_DOMAIN = "supplier.example"
PRESS = "press@supplier.example"

MAILBOXES = {
    "Dana Whitlock": "Plant manager",
    "Luis Ferrando": "Quality engineer",
    "Kerry Osei": "Sales lead",
    "Noor Haddad": "Purchasing",
    "Sam Ibbotson": "Operations",
    "Robin Achterberg": "Finance",
}
SHARED = "Quality shared folder"
OTHERS = ["Owen Castellan", "Alex Marlow", "Jamie Pruitt", "Devi Sundaram", "Marta Oyelaran", "Chris Bellweather"]


def address(name: str) -> str:
    if "@" in name:
        return name
    return name.lower().replace(" ", ".") + "@" + OWN_DOMAIN

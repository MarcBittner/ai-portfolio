"""The five made-up attacks hidden in the week.

Written before any rule was given points, so the points could not shape the attacks.
Each step is (day 1-7, "HH:MM", rule key). Technique numbers live with the rules.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Attack:
    key: str
    name: str
    target: str
    steps: tuple[tuple[int, str, str], ...]


ATTACKS = (
    Attack(
        "spray",
        "Guessed password, then mail sent elsewhere",
        "Finance person 04",
        (
            (2, "02:10", "password_spray"),
            (2, "02:40", "new_place"),
            (2, "02:55", "signin_prompts"),
            (2, "08:05", "mail_forward"),
        ),
    ),
    Attack(
        "attachment",
        "Booby-trapped attachment",
        "Sales laptop 11",
        (
            (3, "10:02", "outside_attachment"),
            (3, "10:04", "powershell"),
            (3, "10:05", "download"),
            (3, "10:20", "autostart"),
            (3, "11:30", "regular_calls"),
        ),
    ),
    Attack(
        "takeover",
        "Passwords read from a server's memory",
        "File server 2",
        (
            (4, "23:15", "remote_desktop"),
            (4, "23:31", "password_memory"),
            (4, "23:44", "account_lookup"),
            (4, "23:52", "network_scan"),
        ),
    ),
    Attack(
        "theft",
        "Files packed up and copied out",
        "Engineering person 17",
        (
            (5, "18:40", "folder_listing"),
            (5, "18:58", "zip_files"),
            (5, "19:25", "cloud_upload"),
            (6, "07:10", "cloud_upload"),
        ),
    ),
    Attack(
        "ransom",
        "Slow preparation to lock up files",
        "Backup server 1",
        (
            (5, "04:20", "scheduled_task"),
            (6, "03:50", "computer_lookup"),
            (7, "02:30", "download"),
            (7, "03:05", "recovery_off"),
        ),
    ),
)

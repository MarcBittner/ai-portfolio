from partdesk import rules, skill
from partdesk.catalog import PART_TYPES, PARTS, REGISTERED, serial_text


def test_the_skill_script_agrees_with_the_rules_for_every_machine_and_part():
    for model, numbers in REGISTERED.items():
        for number in numbers:
            serial = serial_text(model, number)
            for part_type in PART_TYPES:
                rows = [p.public() for p in PARTS.values() if p.model == model and p.part_type == part_type]
                _, printed = skill.pick(serial, rows)
                assert printed.startswith(f"ORDER: {rules.expected(serial, part_type).order} "), (serial, part_type)


def test_skill_frontmatter_stays_within_the_documented_limits():
    head = skill.text().split("---")[1]
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    assert fields["name"] == skill.FOLDER.name and len(fields["name"]) <= 64
    assert 0 < len(fields["description"]) <= 1024

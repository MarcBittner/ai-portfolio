import pytest

from runpermit import form

GOOD = {
    "name": "demo-app", "image": "registry.corp.example/base/demo:1.0", "user": "10001", "ports": "",
    "program_folder": "/opt/demo", "log_file": "", "log_setting": "", "folders": "", "read_only": "yes",
    "memory": "256m", "processes": "100", "rights": "", "passwords": "",
}


@pytest.mark.parametrize("field", sorted(GOOD))
@pytest.mark.parametrize("break_", ["\n", "\r", "\u2028", "\x0b", "\x85"])
def test_a_line_break_cannot_add_a_line_to_the_service_file(field, break_):
    with pytest.raises(form.FormError) as refused:
        form.read({**GOOD, field: GOOD[field] + break_ + "PodmanArgs=--privileged"})
    assert refused.value.field == field
    assert "line break" in refused.value.message


@pytest.mark.parametrize("field,value", [
    ("name", "a b"), ("name", "-x"), ("image", "x --privileged"), ("image", "-v"), ("user", "a;b"),
    ("user", "70000"), ("ports", "80"), ("ports", "0:80"), ("ports", "70000:80"), ("folders", "relative"),
    ("folders", "/var/../etc"), ("folders", "/a:/b"), ("folders", "/a%h"), ("folders", "/"),
    ("folders", "/a/./b"), ("folders", "/a//b"), ("folders", "/a/"), ("folders", "/a,/a"),
    ("program_folder", ""), ("log_file", "$(id)"), ("log_setting", "a=b"), ("read_only", "maybe"),
    ("memory", "lots"), ("processes", "-1"), ("rights", "x y"), ("passwords", "NOEQUALS"),
    ("passwords", "A=b c"), ("passwords", "A=secret:../x"), ("image", "a" * 300),
])
def test_each_field_has_a_strict_form(field, value):
    with pytest.raises(form.FormError) as refused:
        form.read({**GOOD, field: value})
    assert refused.value.field == field


def test_the_account_named_after_the_service_fits_linux():
    with pytest.raises(form.FormError):
        form.read({**GOOD, "name": "a" * 29})


def test_unknown_and_missing_fields_are_refused():
    with pytest.raises(form.FormError):
        form.read({**GOOD, "extra": "1"})
    with pytest.raises(form.FormError):
        form.read({k: v for k, v in GOOD.items() if k != "user"})
    with pytest.raises(form.FormError):
        form.read({**GOOD, "user": 5})


def test_a_password_name_is_given_once():
    with pytest.raises(form.FormError):
        form.read({**GOOD, "passwords": "A=one,A=two"})

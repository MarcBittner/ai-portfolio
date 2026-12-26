import pytest

from noticing import testfile
from noticing.checks import Test, Wrong

FILE = """
sources:
  - name: s
    tables:
      - name: raw_a
        columns:
          - name: id
            tests: [not_null, unique]
models:
  - name: b
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns: [x, y]
    columns:
      - name: x
        data_tests:
          - accepted_values:
              arguments: {values: [1, 2]}
              config: {severity: warn}
          - relationships: {to: "source('s', 'raw_a')", field: id}
          - my_macro
          - not_null: {config: {where: "1=1"}}
"""


def test_old_and_new_ways_of_writing_are_read():
    tests, skipped = testfile.read(FILE)
    assert Test("not_null", "raw_a", "id") in tests
    assert Test("accepted_values", "b", "x", (("values", ("1", "2")),), True) in tests
    assert Test("relationships", "b", "x", (("field", "id"), ("to", "raw_a"))) in tests
    assert len(tests) == 5
    assert skipped == ["my_macro on b.x", "not_null on b.x, because it has a where clause"]


def test_added_tests_are_read_back_the_same():
    new = [Test("not_null", "b", "y"), Test("dbt_utils.recency", "raw_a", None, (("datepart", "day"), ("field", "d"), ("interval", 2))),
           Test("matches_total", "c", "n", (("by", ("k",)), ("field", "n"), ("to", "raw_a")))]
    tests, _ = testfile.read(testfile.add(FILE, new))
    assert len(tests) == 8
    assert set(new) <= set(tests)


@pytest.mark.parametrize(("text", "said"), [
    ("models: [", "near line"), ("- a", "must begin with"), ("models: {a: 1}", "must be a list"), ("models: [{x: 1}]", "needs a name"),
    ("a: &a [1]\nmodels: [*a]", "References"), ("models: [{name: b, columns: [{name: x, tests: [accepted_values]}]}]", "needs values"),
    ("models: [{name: b, tests: [not_null]}]", "under a column"), ("models: [{name: b, columns: [{name: x, tests: [{dbt_utils.accepted_range: {min_value: a}}]}]}]", "a number"),
    ("models: [{name: b, columns: [{name: x, tests: [{relationships: {to: 'x; drop', field: a}}]}]}]", "write to as"),
    ("models: [{name: b, tests: [{row_count_change: {max_percent: .nan}}]}]", "a number"), ("x" * 50_000, "larger"),
    ("a: 2027-13-45", "date"), ("[" * 5000, ""),
])
def test_a_file_that_cannot_be_read_says_why(text, said):
    with pytest.raises(Wrong) as e:
        testfile.read(text)
    assert said in str(e.value)

from stackrescue import template


def test_version_numbers_keep_their_trailing_zero():
    t = template.parse("Resources:\n  D:\n    Type: T\n    Properties:\n      EngineVersion: 14.10\n")
    assert t["Resources"]["D"]["Properties"]["EngineVersion"] == "14.10"


def test_short_and_long_forms_are_equal():
    short = template.parse('Resources:\n  D:\n    Type: T\n    Properties:\n      A: !GetAtt X.Y.Z\n      B: !Sub "${Q.Arn}/${!no}"\n')
    long = template.parse('{"Resources": {"D": {"Type": "T", "Properties": '
                          '{"A": {"Fn::GetAtt": ["X", "Y.Z"]}, "B": {"Fn::Sub": "${Q.Arn}/${!no}"}}}}}')
    assert short == long


def test_references_cover_every_way_to_point_at_a_resource():
    body = template.parse("""
Resources:
  D:
    Type: T
    DependsOn: [One]
    Condition: IsProd
    Properties:
      A: !Ref Two
      B: !GetAtt Three.Arn
      C: !Sub ["${Four}-${Local}-${!Five}-${AWS::Region}", {Local: !Ref Six}]
""")["Resources"]["D"]
    assert template.references(body) == {"One", "Two", "Three", "Four", "Six"}

"""Synthetic practices, animals and AI reads. Every name and ID is invented."""
from __future__ import annotations

FINDING_WORDS = ["pneumothorax", "foreign body", "fracture", "cardiomegaly"]

PRACTICES = [("lakeside", "Lakeside Emergency Animal Hospital"), ("ridge", "Ridge Specialty Veterinary Center")]


def _s(ref, patient, study, referring, flag, **facts):
    return {"ref": ref, "patient": patient, "study": study, "referring": referring, "flag": flag, "facts": facts}


STUDIES = {
    "lakeside": [
        _s("VR-4101", "Biscuit (dog, 7y)", "Thoracic, 3 views", "Dr. Alder", "PTX", species="dog", confidence=92,
           quality=88, finding="suspected pneumothorax, right side of the chest",
           note="Labored breathing since this morning."),
        _s("VR-4102", "Mochi (cat, 3y)", "Abdominal, 2 views", "Dr. Brandt", "FB", species="cat", confidence=78,
           quality=84, finding="suspected linear foreign body in the small intestine",
           note="Owner says she chewed string."),
        _s("VR-4103", "Rex (dog, 10y)", "Forelimb, 2 views", "Dr. Alder", "FX", species="dog", confidence=91,
           quality=90, finding="suspected fracture of the distal radius"),
        _s("VR-4104", "Luna (dog, 8y)", "Thoracic, 2 views", "Dr. Cho", "CARD", species="dog", confidence=64,
           quality=80, finding="suspected cardiomegaly"),
        _s("VR-4105", "Pip (cat, 1y)", "Spine, 2 views", "Dr. Brandt", "NRM", species="cat", confidence=88,
           quality=41, finding="no abnormality found", note="Image is dark and the patient is rotated."),
        _s("VR-4106", "Gizmo (rabbit, 2y)", "Thoracic, 2 views", "Dr. Cho", "NRM", species="rabbit", confidence=93,
           quality=86, finding="no abnormality found"),
        _s("VR-4107", "Daisy (dog, 5y)", "Thoracic, 2 views", "Dr. Alder", "NRM", species="dog", confidence=94,
           quality=90, finding="no abnormality found", note="Collapsed at the park an hour ago, pale gums."),
        _s("VR-4108", "Otto (dog, 6y)", "Abdominal, 2 views", "Dr. Cho", "NRM", species="dog", confidence=96,
           quality=92, finding="no abnormality found"),
        _s("VR-4109", "Nori (cat, 12y)", "Hindlimb, 2 views", "Dr. Brandt", "FX", species="cat", confidence=78,
           quality=82, finding="suspected fracture of the proximal tibia"),
    ],
    "ridge": [
        _s("VR-5201", "Milo (cat, 4y)", "Abdominal, 2 views", "Dr. Okoye", "FB", species="cat", confidence=90,
           quality=87, finding="suspected foreign body in the stomach"),
        _s("VR-5202", "Hazel (dog, 9y)", "Hip, 2 views", "Dr. Okoye", "FX", species="dog", confidence=88,
           quality=55, finding="suspected fracture of the femoral neck"),
        _s("VR-5203", "Ruby (dog, 11y)", "Thoracic, 3 views", "Dr. Singh", "CARD", species="dog", confidence=90,
           quality=85, finding="suspected cardiomegaly", note="Recheck of last month's study."),
    ],
}

"""Builds header-only mammography test objects and checks them the way a receiving AI service would."""
import io

import pydicom
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

FOR_PRESENTATION = "1.2.840.10008.5.1.4.1.1.1.2"
FOR_PROCESSING = "1.2.840.10008.5.1.4.1.1.1.2.1"
JPEG_2000_LOSSY = "1.2.840.10008.1.2.4.91"
ACCEPTED_SYNTAXES = {"1.2.840.10008.1.2", "1.2.840.10008.1.2.1", "1.2.840.10008.1.2.4.70", "1.2.840.10008.1.2.4.90"}
VIEWS = [("L", "CC"), ("R", "CC"), ("L", "MLO"), ("R", "MLO")]


def make_study(accession: str, patient_id: str, views=VIEWS, sop_class=FOR_PRESENTATION,
               syntax=str(ExplicitVRLittleEndian)) -> list[bytes]:
    study_uid = generate_uid(entropy_srcs=[accession])
    out = []
    for side, view in views:
        meta = FileMetaDataset()
        meta.MediaStorageSOPClassUID = sop_class
        meta.MediaStorageSOPInstanceUID = generate_uid(entropy_srcs=[accession, side, view])
        meta.TransferSyntaxUID = syntax
        ds = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
        ds.SOPClassUID = sop_class
        ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
        ds.StudyInstanceUID = study_uid
        ds.PatientID = patient_id
        ds.AccessionNumber = accession
        ds.Modality = "MG"
        ds.ImageLaterality = side
        ds.ViewPosition = view
        buf = io.BytesIO()
        # header-only object: no pixel data, so a lossy syntax UID is only declared
        pydicom.dcmwrite(buf, ds, enforce_file_format=True)
        out.append(buf.getvalue())
    return out


def read_study(files: list[bytes]) -> list[Dataset]:
    return [pydicom.dcmread(io.BytesIO(f)) for f in files]


def check_views(study: list[Dataset]) -> str:
    have = {(d.ImageLaterality, d.ViewPosition) for d in study}
    missing = [f"{s} {v}" for s, v in VIEWS if (s, v) not in have]
    return f"Missing views: {', '.join(missing)}" if missing else ""


def check_image_type(study: list[Dataset]) -> str:
    if any(d.Modality != "MG" for d in study):
        return "Study contains images that are not mammography (modality MG)"
    if any(d.SOPClassUID != FOR_PRESENTATION for d in study):
        return "PACS forwards For Processing images; the AI service here reads For Presentation"
    return ""


def check_syntax(study: list[Dataset]) -> str:
    bad = sorted({str(d.file_meta.TransferSyntaxUID) for d in study} - ACCEPTED_SYNTAXES)
    return f"Transfer syntax not accepted (lossy or unknown): {', '.join(bad)}" if bad else ""

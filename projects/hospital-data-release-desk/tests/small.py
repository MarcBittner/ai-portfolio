"""One tiny delivery, small enough to work every answer out on paper."""

AGREEMENT = """# Data use agreement
2.1 The Hospital discloses a limited data set for research.
2.2 Direct identifiers are removed in the landing zone before research use.
2.3 All dates are shifted by one fixed offset per patient.
3.1 Fields: mrn, first_name, last_name, birth_date, sex, zip, icd10, diagnosis_date, drug, start_date,
test_code, value, unit, collected_date, note_id, note_type, department, note_date, text.
3.2 Note types: progress, pathology.
3.3 Part 2 programs: Recovery Clinic.
4.1 Data stays in us-east-1.
4.2 Raw files are deleted within thirty (30) days.
4.3 Access logs are kept for 365 days.
4.4 Storage uses a customer-managed key.
4.5 No copy may reach a local device.
5.1 Groups smaller than 11 are not reported.
"""

SAFE_HARBOR = AGREEMENT.replace("a limited data set", "de-identified data").replace(
    "2.3 All dates are shifted by one fixed offset per patient.\n", "")

TERMS = """
release_level: {clause: "2.1", value: limited_data_set}
deidentified_by: {clause: "2.2", value: landing_zone}
dates: {clause: "2.3", value: shifted}
fields:
  clause: "3.1"
  value:
    patients: [birth_date, sex, zip]
    diagnoses: [icd10, diagnosis_date]
    treatments: [drug, start_date]
    labs: [test_code, value, unit, collected_date]
    notes: [note_id, note_type, note_date, text]
  landing_only: [mrn, first_name, last_name, department]
note_types: {clause: "3.2", value: [progress, pathology]}
part2_departments: {clause: "3.3", value: [Recovery Clinic]}
regions: {clause: "4.1", value: [us-east-1]}
raw_retention_days: {clause: "4.2", value: 30}
access_log_days: {clause: "4.3", value: 365}
encryption: {clause: "4.4", value: customer_managed_key}
local_copies: {clause: "4.5", value: forbidden}
min_cell: {clause: "5.1", value: 11}
"""

SAFE_TERMS = TERMS.replace("limited_data_set", "deidentified").replace(
    'dates: {clause: "2.3", value: shifted}\n', "")

TF = """
provider "aws" {
  region = var.region
}
variable "region" {
  default = "us-east-1"
}
resource "aws_kms_key" "raw" {
  enable_key_rotation = true
}
resource "aws_s3_bucket" "raw" {
  bucket = "landing-raw"
  tags   = { zone = "landing" }
}
resource "aws_s3_bucket" "logs" {
  bucket = "landing-logs"
}
resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id
  versioning_configuration {
    status = "Enabled"
  }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.raw.arn
    }
  }
}
resource "aws_s3_bucket_lifecycle_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id
  rule {
    id     = "delete-raw"
    status = "Enabled"
    filter {}
    expiration {
      days = 21
    }
    noncurrent_version_expiration {
      noncurrent_days = 6
    }
  }
}
resource "aws_s3_bucket_logging" "raw" {
  bucket        = aws_s3_bucket.raw.id
  target_bucket = aws_s3_bucket.logs.id
  target_prefix = "raw/"
}
resource "aws_s3_bucket_public_access_block" "raw" {
  bucket                  = aws_s3_bucket.raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_appstream_stack" "desk" {
  name = "research"
  user_settings {
    action     = "CLIPBOARD_COPY_TO_LOCAL_DEVICE"
    permission = "DISABLED"
  }
  user_settings {
    action     = "FILE_DOWNLOAD"
    permission = "DISABLED"
  }
  user_settings {
    action     = "PRINTING_TO_LOCAL_DEVICE"
    permission = "DISABLED"
  }
}
"""

# Study used throughout: C34, age 18-75 at diagnosis, treated within 42 days, HGB >= 9 before treatment, ECOG <= 1.
#  A  eligible: treated day 20, HGB 12.0, ECOG 1
#  B  treated on day 43, one day too late
#  C  last HGB before treatment is 8.9 (an earlier 11 and a later 12 must not count)
#  D  no ECOG written anywhere: cannot tell
#  E  aged 76 at diagnosis
#  F  breast cancer, not in the study
FILES = {
    "patients": """mrn,first_name,last_name,birth_date,sex,zip
40010001,Anna,Whitlock,1960-05-01,F,03601
40010002,Boris,Tenning,1960-05-01,M,60614
40010003,Carla,Osgood,1960-05-01,F,60614
40010004,Dmitri,Falkner,1960-05-01,M,60614
40010005,Edith,Quarles,1949-02-28,F,60614
40010006,Fiona,Harkness,1960-05-01,F,60614
""",
    "diagnoses": """mrn,icd10,diagnosis_date
40010001,C34.11,2025-03-01
40010002,C34.11,2025-03-01
40010003,C34.90,2025-03-01
40010004,C34.90,2025-03-01
40010005,C34.90,2025-03-01
40010006,C50.911,2025-03-01
""",
    "treatments": """mrn,drug,start_date
40010001,osimertinib,2025-03-21
40010002,osimertinib,2025-04-13
40010003,pemetrexed,2025-03-20
40010004,pemetrexed,2025-03-20
40010005,pemetrexed,2025-03-20
40010006,letrozole,2025-03-20
""",
    "labs": """mrn,test_code,value,unit,collected_date
40010001,HGB,12.0,g/dL,2025-03-10
40010002,HGB,120,g/L,2025-03-10
40010003,HGB,11.0,g/dL,2025-03-02
40010003,HGB,8.9,g/dL,2025-03-15
40010003,HGB,12.0,g/dL,2025-04-15
40010004,HGB,12.0,g/dL,2025-03-10
40010005,HGB,12.0,g/dL,2025-03-10
40010006,HGB,12.0,g/dL,2025-03-10
""",
    "notes": """note_id,mrn,note_type,department,note_date,text
n1,40010001,progress,Oncology,2025-03-12,"Anna Whitlock seen on 03/12/2025. ECOG 1. MRN 40010001."
n2,40010002,progress,Oncology,2025-03-12,Mr. Tenning is well. ECOG PS: 0.
n3,40010003,progress,Oncology,2025-03-12,ECOG 1 today.
n4,40010004,progress,Oncology,2025-03-12,Feeling better.
n5,40010005,progress,Oncology,2025-03-12,ECOG 1.
n6,40010006,progress,Oncology,2025-03-12,ECOG 0.
""",
}


def workspace(**change):
    from releasedesk.desk import write_manifest

    files = {**FILES, **change.pop("files", {})}
    base = {"name": "Test Hospital", "agreement": AGREEMENT, "terms": TERMS, "terraform": TF, "files": files}
    base.update(change)
    base.setdefault("manifest", write_manifest(files))
    return base

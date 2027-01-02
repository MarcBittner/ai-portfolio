resource "aws_lakeformation_data_lake_settings" "lake" {
  admins                                = ["arn:aws:iam::111122223333:role/lake_admin"]
  allow_full_table_external_data_access = true
}

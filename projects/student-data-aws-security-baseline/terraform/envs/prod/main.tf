module "student_data_baseline" {
  source    = "../../modules/student-data-baseline"
  districts = ["d-oak", "d-pine"]
  vpc_cidr  = "10.20.0.0/16"
  tags      = { owner = "platform-security", managed_by = "terraform" }
}

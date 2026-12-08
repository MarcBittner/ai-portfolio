resource "aws_security_group" "bastion" {
  name = "bastion-ssh"
  tags = { exposure = "internal" }
  ingress {
    from_port = 22
    to_port = 22
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "alb" {
  name = "public-alb"
  tags = { exposure = "public" }
  ingress {
    from_port = 443
    to_port = 443
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "ledger_db" {
  name = "ledger-db"
  tags = { exposure = "internal" }
  ingress {
    from_port = 5432
    to_port = 5432
    cidr_blocks = ["10.0.0.0/16"]
  }
}

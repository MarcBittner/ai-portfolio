variable "name" { type = string }
variable "cidr" { type = string }
variable "zones" { type = map(object({ public = string, private = string })) }

resource "aws_vpc" "this" {
  cidr_block = var.cidr
  tags       = { Name = var.name }
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
}

resource "aws_subnet" "public" {
  for_each          = var.zones
  vpc_id            = aws_vpc.this.id
  availability_zone = each.key
  cidr_block        = each.value.public
}

resource "aws_subnet" "private" {
  for_each          = var.zones
  vpc_id            = aws_vpc.this.id
  availability_zone = each.key
  cidr_block        = each.value.private
}

resource "aws_eip" "egress" {
  for_each = var.zones
  domain   = "vpc"
}

resource "aws_nat_gateway" "egress" {
  for_each      = var.zones
  allocation_id = aws_eip.egress[each.key].id
  subnet_id     = aws_subnet.public[each.key].id
}

output "vpc_id" { value = aws_vpc.this.id }
output "private_subnet_ids" { value = [for s in aws_subnet.private : s.id] }
output "egress_ips" { value = [for e in aws_eip.egress : e.public_ip] }

resource "aws_vpc" "network" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_hostnames = true
}

resource "aws_subnet" "network_private" {
  count             = 2
  vpc_id            = aws_vpc.network.id
  cidr_block        = cidrsubnet(aws_vpc.network.cidr_block, 4, count.index)
  availability_zone = "${var.region}${["a", "b"][count.index]}"
}

resource "aws_subnet" "network_public" {
  vpc_id            = aws_vpc.network.id
  cidr_block        = cidrsubnet(aws_vpc.network.cidr_block, 4, 8)
  availability_zone = "${var.region}a"
}

resource "aws_internet_gateway" "network" {
  vpc_id = aws_vpc.network.id
}

resource "aws_eip" "network_nat" {
  domain = "vpc"
}

resource "aws_nat_gateway" "network" {
  allocation_id = aws_eip.network_nat.id
  subnet_id     = aws_subnet.network_public.id
}

resource "aws_route_table" "network_private" {
  vpc_id = aws_vpc.network.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.network.id
  }
}

resource "aws_route_table" "network_public" {
  vpc_id = aws_vpc.network.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.network.id
  }
}

resource "aws_route_table_association" "network_private" {
  count          = 2
  subnet_id      = aws_subnet.network_private[count.index].id
  route_table_id = aws_route_table.network_private.id
}

resource "aws_route_table_association" "network_public" {
  subnet_id      = aws_subnet.network_public.id
  route_table_id = aws_route_table.network_public.id
}

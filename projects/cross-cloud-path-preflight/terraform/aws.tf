# Contact center and file intake networks, joined by a transit gateway.

resource "aws_vpc" "contact" {
  cidr_block = "10.60.0.0/16"
  tags       = { Name = "vpc-contact-center" }
}

resource "aws_subnet" "contact_a" {
  vpc_id            = aws_vpc.contact.id
  cidr_block        = "10.60.16.0/20"
  availability_zone = "us-east-1a"
  tags              = { Name = "contact-center-a" }
}

resource "aws_subnet" "contact_b" {
  vpc_id            = aws_vpc.contact.id
  cidr_block        = "10.60.64.0/20"
  availability_zone = "us-east-1b"
  tags              = { Name = "contact-center-b" }
}

resource "aws_vpc" "intake" {
  cidr_block = "10.70.0.0/16"
  tags       = { Name = "vpc-file-intake" }
}

resource "aws_subnet" "intake" {
  vpc_id            = aws_vpc.intake.id
  cidr_block        = "10.70.1.0/24"
  availability_zone = "us-east-1a"
  tags              = { Name = "file-intake" }
}

resource "aws_subnet" "intake_b" {
  vpc_id            = aws_vpc.intake.id
  cidr_block        = "10.70.2.0/24"
  availability_zone = "us-east-1b"
  tags              = { Name = "file-intake-b" }
}

resource "aws_ec2_transit_gateway" "main" {
  description = "tgw-main"
  tags        = { Name = "tgw-main" }
}

resource "aws_ec2_transit_gateway_vpc_attachment" "contact" {
  transit_gateway_id = aws_ec2_transit_gateway.main.id
  vpc_id             = aws_vpc.contact.id
  subnet_ids         = [aws_subnet.contact_a.id, aws_subnet.contact_b.id]
}

resource "aws_ec2_transit_gateway_vpc_attachment" "intake" {
  transit_gateway_id = aws_ec2_transit_gateway.main.id
  vpc_id             = aws_vpc.intake.id
  subnet_ids         = [aws_subnet.intake.id, aws_subnet.intake_b.id]
}

resource "aws_customer_gateway" "azure" {
  bgp_asn    = 65515
  ip_address = azurerm_public_ip.gateway.ip_address
  type       = "ipsec.1"
  tags       = { Name = "cgw-azure-hub" }
}

resource "aws_vpn_connection" "azure" {
  customer_gateway_id = aws_customer_gateway.azure.id
  transit_gateway_id  = aws_ec2_transit_gateway.main.id
  type                = "ipsec.1"
  static_routes_only  = true
  tags                = { Name = "vpn-azure-hub" }
}

resource "aws_ec2_transit_gateway_route" "azure" {
  for_each                       = toset(["10.10.0.0/16", "10.20.0.0/16", "10.30.0.0/16"])
  destination_cidr_block         = each.value
  transit_gateway_attachment_id  = aws_vpn_connection.azure.transit_gateway_attachment_id
  transit_gateway_route_table_id = aws_ec2_transit_gateway.main.association_default_route_table_id
}

resource "aws_route_table" "contact" {
  vpc_id = aws_vpc.contact.id
  route {
    cidr_block         = "10.0.0.0/8"
    transit_gateway_id = aws_ec2_transit_gateway.main.id
  }
  tags = { Name = "rt-contact-center" }
}

resource "aws_route_table_association" "contact_a" {
  subnet_id      = aws_subnet.contact_a.id
  route_table_id = aws_route_table.contact.id
}

resource "aws_route_table_association" "contact_b" {
  subnet_id      = aws_subnet.contact_b.id
  route_table_id = aws_route_table.contact.id
}

resource "aws_route_table" "intake" {
  vpc_id = aws_vpc.intake.id
  route {
    cidr_block         = "10.0.0.0/8"
    transit_gateway_id = aws_ec2_transit_gateway.main.id
  }
  tags = { Name = "rt-file-intake" }
}

resource "aws_route_table_association" "intake" {
  subnet_id      = aws_subnet.intake.id
  route_table_id = aws_route_table.intake.id
}

resource "aws_route_table_association" "intake_b" {
  subnet_id      = aws_subnet.intake_b.id
  route_table_id = aws_route_table.intake.id
}

# Workloads

resource "aws_security_group" "eligibility" {
  name        = "eligibility-lookup"
  description = "Member eligibility lookup for the contact flow"
  vpc_id      = aws_vpc.contact.id
}

resource "aws_vpc_security_group_egress_rule" "eligibility_claims" {
  security_group_id = aws_security_group.eligibility.id
  cidr_ipv4         = "10.20.1.0/24"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_lambda_function" "eligibility" {
  function_name = "eligibility-lookup"
  role          = "arn:aws:iam::111111111111:role/eligibility-lookup"
  runtime       = "python3.12"
  handler       = "app.handler"
  s3_bucket     = "artifacts-prod-example"
  s3_key        = "eligibility-lookup.zip"
  vpc_config {
    subnet_ids         = [aws_subnet.contact_a.id, aws_subnet.contact_b.id]
    security_group_ids = [aws_security_group.eligibility.id]
  }
}

resource "aws_security_group" "agent_screen" {
  name        = "agent-screen"
  description = "Agent screen service"
  vpc_id      = aws_vpc.contact.id
}

resource "aws_vpc_security_group_ingress_rule" "agent_screen_claims" {
  security_group_id = aws_security_group.agent_screen.id
  cidr_ipv4         = "10.20.1.0/24"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_instance" "agent_screen" {
  ami                    = "ami-00000000000000001"
  instance_type          = "t3.medium"
  subnet_id              = aws_subnet.contact_b.id
  private_ip             = "10.60.64.30"
  vpc_security_group_ids = [aws_security_group.agent_screen.id]
  tags                   = { Name = "agent-screen" }
}

resource "aws_security_group" "intake" {
  name        = "file-intake"
  description = "Enrollment file intake"
  vpc_id      = aws_vpc.intake.id
}

resource "aws_vpc_security_group_ingress_rule" "intake_desktops" {
  security_group_id = aws_security_group.intake.id
  cidr_ipv4         = "10.30.1.0/24"
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
}

resource "aws_vpc_security_group_egress_rule" "intake_sql" {
  security_group_id = aws_security_group.intake.id
  cidr_ipv4         = "10.20.2.0/24"
  ip_protocol       = "tcp"
  from_port         = 1433
  to_port           = 1433
}

resource "aws_instance" "intake" {
  ami                    = "ami-00000000000000001"
  instance_type          = "t3.medium"
  subnet_id              = aws_subnet.intake.id
  private_ip             = "10.70.1.20"
  vpc_security_group_ids = [aws_security_group.intake.id]
  tags                   = { Name = "file-intake" }
}

# Names: AWS asks the resolver in the Azure hub for the private zones.

resource "aws_security_group" "dns_out" {
  name        = "dns-out"
  description = "Outbound resolver endpoint"
  vpc_id      = aws_vpc.intake.id
}

resource "aws_route53_resolver_endpoint" "out" {
  name               = "out-to-azure"
  direction          = "OUTBOUND"
  security_group_ids = [aws_security_group.dns_out.id]
  ip_address { subnet_id = aws_subnet.intake.id }
  ip_address { subnet_id = aws_subnet.intake_b.id }
}

resource "aws_route53_resolver_rule" "azure" {
  for_each             = { sql = "database.windows.net", claims = "claims.internal" }
  name                 = "to-azure-${each.key}"
  domain_name          = each.value
  rule_type            = "FORWARD"
  resolver_endpoint_id = aws_route53_resolver_endpoint.out.id
  target_ip { ip = "10.10.2.4" }
}

resource "aws_route53_resolver_rule_association" "sql_intake" {
  resolver_rule_id = aws_route53_resolver_rule.azure["sql"].id
  vpc_id           = aws_vpc.intake.id
}

resource "aws_route53_resolver_rule_association" "claims_contact" {
  resolver_rule_id = aws_route53_resolver_rule.azure["claims"].id
  vpc_id           = aws_vpc.contact.id
}

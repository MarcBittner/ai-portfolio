package outagereview;

import java.util.function.Function;

/** Changes single values in a Terraform file and leaves everything else as written. */
final class TerraformEdit {
    static String set(String text, Function<Terraform, Hcl.Block> where, String name, int value) {
        return put(text, where.apply(new Terraform(text)), name, String.valueOf(value));
    }

    static String setText(String text, Function<Terraform, Hcl.Block> where, String name, String value) {
        return put(text, where.apply(new Terraform(text)), name, '"' + value + '"');
    }

    static String maxReceiveCount(String text, int value) {
        Terraform tf = new Terraform(text);
        Hcl.Attr a = tf.hcl.maxReceiveCount(tf.redrive.orElseThrow()).orElseThrow();
        return text.substring(0, a.start()) + value + text.substring(a.end());
    }

    static String cap(String text, int workers) {
        Hcl.Block mapping = new Terraform(text).mapping;
        if (mapping.child("scaling_config").isPresent()) {
            return put(text, mapping.child("scaling_config").get(), "maximum_concurrency", String.valueOf(workers));
        }
        String indent = indent(text, mapping);
        return beforeEnd(text, mapping, "\n" + indent + "scaling_config {\n" + indent + "  maximum_concurrency = " + workers + "\n" + indent + "}\n");
    }

    static String addProxy(String text) {
        String db = new Terraform(text).database.label(1);
        return text.stripTrailing() + """


                resource "aws_db_proxy" "%1$s" {
                  name           = "%1$s-proxy"
                  engine_family  = "POSTGRESQL"
                  role_arn       = var.proxy_role_arn
                  vpc_subnet_ids = var.proxy_subnet_ids
                  require_tls    = true

                  auth {
                    auth_scheme = "SECRETS"
                    secret_arn  = var.proxy_secret_arn
                  }
                }

                resource "aws_db_proxy_default_target_group" "%1$s" {
                  db_proxy_name = aws_db_proxy.%1$s.name
                }

                resource "aws_db_proxy_target" "%1$s" {
                  db_proxy_name          = aws_db_proxy.%1$s.name
                  target_group_name      = aws_db_proxy_default_target_group.%1$s.name
                  db_instance_identifier = aws_db_instance.%1$s.identifier
                }

                variable "proxy_role_arn" {
                  type = string
                }

                variable "proxy_secret_arn" {
                  type = string
                }

                variable "proxy_subnet_ids" {
                  type = list(string)
                }
                """.formatted(db);
    }

    private static String put(String text, Hcl.Block block, String name, String value) {
        Hcl.Attr old = block.attrs().get(name);
        if (old != null) return text.substring(0, old.start()) + value + text.substring(old.end());
        return beforeEnd(text, block, indent(text, block) + name + " = " + value + "\n");
    }

    private static String beforeEnd(String text, Hcl.Block block, String addition) {
        int lineStart = text.lastIndexOf('\n', block.bodyEnd() - 1) + 1;
        boolean ownLine = lineStart >= block.bodyStart() && text.substring(lineStart, block.bodyEnd()).isBlank();
        int at = ownLine ? lineStart : block.bodyEnd();
        return text.substring(0, at) + (ownLine ? "" : "\n") + addition + text.substring(at);
    }

    private static String indent(String text, Hcl.Block block) {
        int lineStart = text.lastIndexOf('\n', block.start() - 1) + 1;
        String before = text.substring(lineStart, block.start());
        return (before.isBlank() ? before : "") + "  ";
    }

    private TerraformEdit() {}
}

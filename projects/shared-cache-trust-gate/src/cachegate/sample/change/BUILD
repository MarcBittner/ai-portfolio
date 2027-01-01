# What each target says it reads. The shared cache builds its key from these lines.

action(
    name = "route_table",
    run = "tools/build_routes.py",
    inputs = [
        "routes/chat.route",
        "routes/embed.route",
    ],
    outputs = ["out/route_table.json"],
)

action(
    name = "gateway_config",
    run = "tools/render_config.py",
    inputs = ["config/gateway.json"],
    deps = ["route_table"],
    outputs = ["out/gateway.conf"],
)

test(
    name = "gateway_test",
    run = "tests/gateway_test.py",
    inputs = ["config/gateway.json"],
    deps = ["gateway_config"],
)

action(
    name = "client_sdk",
    run = "tools/build_client.py",
    inputs = ["api/schema.json"],
    outputs = ["out/client.py"],
)

action(
    name = "error_docs",
    run = "tools/render_errors.py",
    inputs = ["docs/errors.txt"],
    outputs = ["out/errors.html"],
)

action(
    name = "edge_bundle",
    run = "tools/bundle_edge.py",
    inputs = ["deploy/edge.json"],
    outputs = ["out/edge.json"],
)

action(
    name = "image_manifest",
    run = "tools/describe_image.py",
    inputs = ["image/layers.txt"],
    outputs = ["out/image.json"],
)

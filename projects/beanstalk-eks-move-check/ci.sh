# ci-tools:
# Lint and tests run inside the image: they need the C# service, nginx and kubeconform.
docker build --target test .
ci_image

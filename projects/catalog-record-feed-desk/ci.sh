# ci-tools: node
cd web; ci_node; cd ..
ci_service postgres
docker run --rm --label "$label" --network host -e DATABASE_URL -v "$PWD:/src:ro" maven:3.9-eclipse-temurin-21 \
  sh -ec 'cp -r /src /tmp/build && cd /tmp/build && mvn -B -ntp -q test'
ci_image

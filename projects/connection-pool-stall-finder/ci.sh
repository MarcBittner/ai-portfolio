# ci-tools: node
# Java tests run inside the image build (mvn verify).
cd web; ci_node; cd ..
ci_image

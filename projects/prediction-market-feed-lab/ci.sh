# ci-tools: java
rm -rf out out-test
mkdir out out-test
javac -Xlint:all -d out $(find src/main/java -name '*.java')
javac -cp out -d out-test src/test/java/lab/Tests.java
cp src/main/resources/* out/
java -cp out:out-test lab.Tests

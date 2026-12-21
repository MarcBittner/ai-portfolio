# ci-tools: java
rm -rf out out-test
mkdir out out-test
javac -d out $(find src/main/java -name '*.java')
javac -cp out -d out-test src/test/java/desk/TriageTest.java
java -cp out:out-test desk.TriageTest

# ci-tools: java
./build.sh
g++ -std=c++17 -Wall -Wextra -Werror -Iinclude tests/core_test.cpp -o build/core_test -Lbuild -levsdk
LD_LIBRARY_PATH=build build/core_test
: "${JAVA_HOME:?a JDK is required for the JNI tests}"
g++ -std=c++17 -O2 -fPIC -shared -Wall -Werror -Iinclude -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" \
  jni/evsdk_jni.cpp -o build/libevsdk_jni.so -Lbuild -levsdk
"$JAVA_HOME/bin/javac" -Xlint:all -Werror -d build/classes java/dev/evsdk/Session.java tests/SessionTest.java
LD_LIBRARY_PATH=build "$JAVA_HOME/bin/java" -Xcheck:jni -Djava.library.path=build -cp build/classes SessionTest
ci_python

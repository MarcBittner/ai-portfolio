#!/bin/sh
# Runs the server and one check while the image is built and keeps the loaded classes in archives (class data
# sharing). A cold start and each check then map those files instead of loading several thousand classes again.
set -e
cat >/tmp/Once.java <<'JAVA'
import java.io.DataOutputStream;
import java.nio.file.*;

class Once {
    public static void main(String[] args) throws Exception {
        String code = "public class A { static int x(int a) { return a > 2 ? a : 0; } }";
        String test = "import static org.junit.jupiter.api.Assertions.*; import org.junit.jupiter.api.Test;"
            + " class T { @Test void t() { assertEquals(3, A.x(3)); } }";
        try (DataOutputStream out = new DataOutputStream(System.out)) {
            for (String s : new String[] {"", code, test}) {
                out.writeInt(s.length());
                out.writeBytes(s);
            }
        }
    }
}
JAVA
java /tmp/Once.java >/tmp/once.bin
jars=$(ls /app/worker/*.jar | LC_ALL=C sort | paste -sd: -)
java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=/app/worker/worker.jsa -cp "$jars" blindspots.worker.Main 40 </tmp/once.bin >/tmp/once.json
grep -q '"verdict":"gaps"' /tmp/once.json

PORT=18199 java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=/app/server.jsa -cp "/app/server/*" blindspots.server.App &
pid=$!
for _ in $(seq 60); do
  if curl -fs "http://127.0.0.1:18199/api/samples" >/dev/null; then break; fi
  sleep 1
done
curl -fs "http://127.0.0.1:18199/health"
kill $pid
wait $pid || true
test -s /app/server.jsa
rm -f /tmp/Once.java /tmp/once.*

package lab

import "testing"

func TestKillRounds(t *testing.T) {
	if ackKey("w1", 1, 7) == ackKey("w1", 2, 7) {
		t.Error("two rounds wrote the same key, so the first hides what the second loses")
	}
	if (failover{suspect: NodeTimeout / 2}).valid() || !(failover{suspect: NodeTimeout + 1}).valid() {
		t.Error("a round suspected before the node timeout is not a measurement")
	}
	sent, pong, ok := pingState("abc 127.0.0.1:1@2 master - 0 1700000000123 1 connected 0-1\n", "abc")
	if !ok || sent != 0 || pong != 1700000000123 {
		t.Errorf("pingState = %d %d %v", sent, pong, ok)
	}
}

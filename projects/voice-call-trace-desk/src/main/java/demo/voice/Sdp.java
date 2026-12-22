package demo.voice;

/** The audio address and port an SDP offer or answer asks the other side to send RTP to (RFC 4566). */
public record Sdp(String address, int port) {

    public static Sdp parse(String body) {
        String address = null;
        int port = -1;
        for (String line : body.split("\r\n")) {
            if (line.startsWith("c=IN IP4 ")) address = line.substring(9).trim();
            if (line.startsWith("m=audio ")) port = Integer.parseInt(line.split(" ")[1]);
        }
        if (address == null || port < 0) throw new IllegalArgumentException("SDP has no audio address or port");
        return new Sdp(address, port);
    }

    public String encode() {
        return "v=0\r\no=- 1 1 IN IP4 " + address + "\r\ns=call\r\nc=IN IP4 " + address + "\r\nt=0 0\r\n"
            + "m=audio " + port + " RTP/AVP 0\r\na=rtpmap:0 PCMU/8000\r\na=ptime:20\r\n";
    }

    public boolean isPrivate() {
        return address.matches("(10\\.|192\\.168\\.|172\\.(1[6-9]|2\\d|3[01])\\.).*");
    }
}

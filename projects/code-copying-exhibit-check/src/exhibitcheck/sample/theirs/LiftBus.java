package field.bus;

import java.nio.ByteBuffer;

/** Bus access. */
public class LiftBus {
    private final Port port;

    public StatusFrame poll() {
        return decode(port.read(14));
    }

    static StatusFrame decode(ByteBuffer in) {
        StatusFrame frame = new StatusFrame();
        frame.version = in.get() & 0xFF;
        frame.carId = in.getShort() & 0xFFFF;
        frame.floor = in.get();
        frame.doorState = DoorState.of(in.get() & 0x03);
        frame.loadKilograms = in.getShort() & 0xFFFF;
        frame.faultCode = in.getInt();
        frame.checksum = in.getShort() & 0xFFFF;
        if (frame.checksum != crc16(in.array(), 0, 12)) {
            throw new FrameException("bad checksum");
        }
        return frame;
    }
}

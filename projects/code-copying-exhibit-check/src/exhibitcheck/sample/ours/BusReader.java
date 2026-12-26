package lift.bus;

import java.nio.ByteBuffer;

/** Reads the status a lift sends. */
public final class BusReader {
    public static StatusFrame readStatusFrame(ByteBuffer buffer) {
        StatusFrame frame = new StatusFrame();
        frame.version = buffer.get() & 0xFF;
        frame.carId = buffer.getShort() & 0xFFFF;
        frame.floor = buffer.get();
        frame.doorState = DoorState.of(buffer.get() & 0x03);
        frame.loadKilograms = buffer.getShort() & 0xFFFF;
        frame.faultCode = buffer.getInt();
        frame.checksum = buffer.getShort() & 0xFFFF;
        if (frame.checksum != crc16(buffer.array(), 0, 12)) {
            throw new FrameException("bad checksum");
        }
        return frame;
    }
}

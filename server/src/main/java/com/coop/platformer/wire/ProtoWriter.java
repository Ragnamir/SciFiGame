package com.coop.platformer.wire;

/** Protobuf wire constants and varint helpers shared by encoders. */
public final class ProtoWriter {
    public static final int WIRE_VARINT = 0;
    public static final int WIRE_FIXED64 = 1;
    public static final int WIRE_LENGTH_DELIMITED = 2;
    public static final int WIRE_FIXED32 = 5;

    private ProtoWriter() {
    }
}

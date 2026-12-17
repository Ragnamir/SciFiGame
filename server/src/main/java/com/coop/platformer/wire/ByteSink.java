package com.coop.platformer.wire;

import java.nio.charset.StandardCharsets;

/**
 * Growable protobuf wire writer over a reusable byte array.
 *
 * <p>Encoding never allocates once the array is large enough, which is what
 * lets the tick write snapshots without touching the heap.  Growth (welcome,
 * error text) is allowed because it only happens off the hot path.
 */
public final class ByteSink {
    private byte[] buffer;
    private int position;

    public ByteSink(int initialCapacity) {
        this.buffer = new byte[initialCapacity];
    }

    public void reset() {
        position = 0;
    }

    public int position() {
        return position;
    }

    public byte[] array() {
        return buffer;
    }

    public void ensure(int extra) {
        if (position + extra <= buffer.length) {
            return;
        }
        int capacity = buffer.length;
        while (capacity < position + extra) {
            capacity <<= 1;
        }
        byte[] grown = new byte[capacity];
        System.arraycopy(buffer, 0, grown, 0, position);
        buffer = grown;
    }

    public void varint(long value) {
        ensure(10);
        while ((value & ~0x7FL) != 0L) {
            buffer[position++] = (byte) ((value & 0x7F) | 0x80);
            value >>>= 7;
        }
        buffer[position++] = (byte) value;
    }

    public void tag(int field, int wireType) {
        varint(((long) field << 3) | wireType);
    }

    public void uint32(int field, int value) {
        tag(field, ProtoWriter.WIRE_VARINT);
        varint(value & 0xFFFFFFFFL);
    }

    public void uint64(int field, long value) {
        tag(field, ProtoWriter.WIRE_VARINT);
        varint(value);
    }

    public void sint32(int field, int value) {
        tag(field, ProtoWriter.WIRE_VARINT);
        varint((((long) value << 1) ^ (value >> 31)) & 0xFFFFFFFFL);
    }

    public void bool(int field, boolean value) {
        tag(field, ProtoWriter.WIRE_VARINT);
        varint(value ? 1 : 0);
    }

    public void bytes(int field, byte[] source, int offset, int length) {
        tag(field, ProtoWriter.WIRE_LENGTH_DELIMITED);
        varint(length);
        ensure(length);
        System.arraycopy(source, offset, buffer, position, length);
        position += length;
    }

    public void string(int field, String value) {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        bytes(field, utf8, 0, utf8.length);
    }

    /**
     * Opens a nested message: writes the tag plus a one byte length placeholder
     * and returns a marker for {@link #endNested(int)}.
     */
    public int beginNested(int field) {
        tag(field, ProtoWriter.WIRE_LENGTH_DELIMITED);
        int marker = position;
        varint(0);
        return marker;
    }

    public void endNested(int marker) {
        int contentLength = position - marker - 1;
        if (contentLength < 0x80) {
            buffer[marker] = (byte) contentLength;
            return;
        }
        int size = varintSize(contentLength);
        ensure(size - 1);
        System.arraycopy(buffer, marker + 1, buffer, marker + size, contentLength);
        position += size - 1;
        int value = contentLength;
        for (int i = 0; i < size; i++) {
            int b = value & 0x7F;
            value >>>= 7;
            buffer[marker + i] = (byte) (i == size - 1 ? b : (b | 0x80));
        }
    }

    public static int varintSize(int value) {
        int size = 1;
        int v = value;
        while ((v & ~0x7F) != 0) {
            v >>>= 7;
            size++;
        }
        return size;
    }
}

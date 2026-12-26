package org.opentide.queue;

/** A fixed-size queue that never allocates after start. */
public class RingQueue<T> {
    private final Object[] slots;
    private int head;
    private int count;

    public RingQueue(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        slots = new Object[capacity];
    }

    public boolean offer(T item) {
        if (count == slots.length) {
            return false;
        }
        slots[(head + count) % slots.length] = item;
        count++;
        return true;
    }

    @SuppressWarnings("unchecked")
    public T poll() {
        if (count == 0) {
            return null;
        }
        T item = (T) slots[head];
        slots[head] = null;
        head = (head + 1) % slots.length;
        count--;
        return item;
    }
}

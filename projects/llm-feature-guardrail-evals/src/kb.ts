export interface Doc { id: string; title: string; body: string }

export const KB: Doc[] = [
  { id: "kb1", title: "Pure functions", body: "A pure function returns the same output for the same input and touches nothing outside itself. That makes it easy to test, cache and reason about. Keep side effects at the edges of the program and pass data in as arguments." },
  { id: "kb2", title: "Map, filter and fold", body: "Map transforms every item of a list, filter keeps the items that pass a test, and fold combines a list into one value. Chaining them replaces most hand written loops and keeps state out of your code." },
  { id: "kb3", title: "Immutability", body: "Immutable data is never changed after it is created; an update returns a new value that shares unchanged parts with the old one. It removes a whole class of bugs where two parts of a program change the same object." },
  { id: "kb4", title: "Option and Either for errors", body: "Option models a value that may be missing and Either models a result that may be an error. Returning them makes failure part of the type, so the compiler forces callers to handle it instead of hoping an exception is caught." },
  { id: "kb5", title: "Recursion and tail calls", body: "Recursion solves a problem by calling the same function on a smaller input. A tail call is a recursive call in the last position, which a compiler can turn into a loop so the stack does not grow." },
  { id: "kb6", title: "Idempotent requests", body: "An idempotent request can be repeated without changing the result beyond the first time. Give each write an idempotency key so a retry after a timeout does not create a duplicate order or charge." },
  { id: "kb7", title: "Caching and invalidation", body: "A cache stores a computed answer close to the caller to save time. Decide how long an entry may be stale and what event invalidates it; a cache without an expiry rule eventually serves wrong data." },
  { id: "kb8", title: "Queues and back pressure", body: "A queue decouples a fast producer from a slow consumer. Bound its size and apply back pressure, otherwise a burst of work fills memory and the whole service fails instead of slowing down." },
];

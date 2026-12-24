export interface Version {
  id: string;
  name: string;
  /** What a reviewer would say for it. */
  idea: string;
  code: string;
  /** SQL that has to run in production before this version can go out. */
  migration?: string;
}

export interface Case {
  id: string;
  name: string;
  story: string;
  setup: string;
  rules: string;
  a: unknown;
  b: unknown;
  versions: Version[];
}

const seat: Case = {
  id: "seat",
  name: "Last seat in a class",
  story: "One seat is left. Two members tap Book.",
  setup: `CREATE TABLE class (id int PRIMARY KEY, capacity int NOT NULL, seats_left int NOT NULL);
CREATE TABLE booking (id serial PRIMARY KEY, class_id int NOT NULL, member_id int NOT NULL);
INSERT INTO class VALUES (7, 1, 1);`,
  rules: `-- No more bookings than seats
SELECT capacity, (SELECT count(*) FROM booking) AS bookings FROM class
WHERE (SELECT count(*) FROM booking) > capacity;
-- The seat counter agrees with the bookings
SELECT seats_left, (SELECT count(*) FROM booking) AS bookings FROM class
WHERE seats_left <> capacity - (SELECT count(*) FROM booking);
-- A member holds one seat at most
SELECT member_id, count(*) AS seats FROM booking GROUP BY member_id HAVING count(*) > 1;
-- Nobody who holds a seat is told the class is full
SELECT request FROM answers JOIN booking ON member_id = (input->>'memberId')::int WHERE status = 409`,
  a: { requestId: "tap-1", classId: 7, memberId: 41 },
  b: { requestId: "tap-2", classId: 7, memberId: 58 },
  versions: [
    {
      id: "agent",
      name: "As the agent wrote it",
      idea: "Reads the seats, checks them, writes the booking. Right for one request.",
      code: `export async function handle(db, input) {
  return db.transaction(async (tx) => {
    const [cls] = await tx.query(
      "SELECT seats_left FROM class WHERE id = $1", [input.classId]);
    if (cls.seats_left < 1) return { status: 409, message: "Class is full" };

    await tx.query("INSERT INTO booking (class_id, member_id) VALUES ($1, $2)",
      [input.classId, input.memberId]);
    await tx.query("UPDATE class SET seats_left = $1 WHERE id = $2",
      [cls.seats_left - 1, input.classId]);
    return { status: 201, message: "Booked" };
  });
}
`,
    },
    {
      id: "lock",
      name: "Lock the class row",
      idea: "The usual review comment. The second request waits, then sees the real number of seats.",
      code: `export async function handle(db, input) {
  return db.transaction(async (tx) => {
    const [cls] = await tx.query(
      "SELECT seats_left FROM class WHERE id = $1 FOR UPDATE", [input.classId]);
    if (cls.seats_left < 1) return { status: 409, message: "Class is full" };

    await tx.query("INSERT INTO booking (class_id, member_id) VALUES ($1, $2)",
      [input.classId, input.memberId]);
    await tx.query("UPDATE class SET seats_left = $1 WHERE id = $2",
      [cls.seats_left - 1, input.classId]);
    return { status: 201, message: "Booked" };
  });
}
`,
    },
    {
      id: "lock-repeat",
      name: "Lock and know the repeat",
      idea: "Under the lock, look for the member's own booking first. A repeat gets the same good news.",
      code: `export async function handle(db, input) {
  return db.transaction(async (tx) => {
    const [cls] = await tx.query(
      "SELECT seats_left FROM class WHERE id = $1 FOR UPDATE", [input.classId]);
    const mine = await tx.query(
      "SELECT id FROM booking WHERE class_id = $1 AND member_id = $2",
      [input.classId, input.memberId]);
    if (mine.length) return { status: 200, message: "Already booked" };
    if (cls.seats_left < 1) return { status: 409, message: "Class is full" };

    await tx.query("INSERT INTO booking (class_id, member_id) VALUES ($1, $2)",
      [input.classId, input.memberId]);
    await tx.query("UPDATE class SET seats_left = $1 WHERE id = $2",
      [cls.seats_left - 1, input.classId]);
    return { status: 201, message: "Booked" };
  });
}
`,
    },
    {
      id: "unique",
      name: "Unique index and one UPDATE",
      idea: "The database refuses the double booking. Fewer steps, but it needs an index first.",
      migration: "CREATE UNIQUE INDEX one_booking_each ON booking (class_id, member_id);",
      code: `export async function handle(db, input) {
  const full = new Error("Class is full");
  try {
    return await db.transaction(async (tx) => {
      const added = await tx.query(
        "INSERT INTO booking (class_id, member_id) VALUES ($1, $2) ON CONFLICT DO NOTHING RETURNING id",
        [input.classId, input.memberId]);
      if (!added.length) return { status: 200, message: "Already booked" };

      const [, taken] = await tx.query(
        "UPDATE class SET seats_left = seats_left - 1 WHERE id = $1 AND seats_left > 0",
        [input.classId]);
      if (!taken) throw full;
      return { status: 201, message: "Booked" };
    });
  } catch (e) {
    if (e === full) return { status: 409, message: "Class is full" };
    throw e;
  }
}
`,
    },
  ],
};

const refund: Case = {
  id: "refund",
  name: "Refund to a card",
  story: "Two support agents open the same complaint. Both press Refund.",
  setup: `CREATE TABLE payment (id int PRIMARY KEY, amount int NOT NULL);
CREATE TABLE refund (id serial PRIMARY KEY, payment_id int NOT NULL, amount int NOT NULL);
INSERT INTO payment VALUES (900, 45);`,
  rules: `-- The card gets its money back once
SELECT count(*) AS refunds_sent FROM outside_calls WHERE name = 'card refund' HAVING count(*) > 1;
-- Our books show each refund that was sent
SELECT o.request FROM outside_calls o WHERE NOT EXISTS (SELECT 1 FROM refund);
-- Our books show one refund
SELECT count(*) AS refunds_in_books FROM refund HAVING count(*) > 1`,
  a: { requestId: "click-1", paymentId: 900 },
  b: { requestId: "click-2", paymentId: 900 },
  versions: [
    {
      id: "agent",
      name: "As the agent wrote it",
      idea: "Checks for an earlier refund, calls the card provider, writes it down.",
      code: `export async function handle(db, input, outside) {
  return db.transaction(async (tx) => {
    const [payment] = await tx.query(
      "SELECT amount FROM payment WHERE id = $1", [input.paymentId]);
    const earlier = await tx.query(
      "SELECT id FROM refund WHERE payment_id = $1", [input.paymentId]);
    if (earlier.length) return { status: 200, message: "Already refunded" };

    await outside.call("card refund", { amount: payment.amount });
    await tx.query("INSERT INTO refund (payment_id, amount) VALUES ($1, $2)",
      [input.paymentId, payment.amount]);
    return { status: 201, message: "Refunded" };
  });
}
`,
    },
    {
      id: "serializable",
      name: "Serializable isolation",
      idea: "The database undoes one of the two. It cannot undo the call to the card provider.",
      code: `export async function handle(db, input, outside) {
  return db.transaction("SERIALIZABLE", async (tx) => {
    const [payment] = await tx.query(
      "SELECT amount FROM payment WHERE id = $1", [input.paymentId]);
    const earlier = await tx.query(
      "SELECT id FROM refund WHERE payment_id = $1", [input.paymentId]);
    if (earlier.length) return { status: 200, message: "Already refunded" };

    await outside.call("card refund", { amount: payment.amount });
    await tx.query("INSERT INTO refund (payment_id, amount) VALUES ($1, $2)",
      [input.paymentId, payment.amount]);
    return { status: 201, message: "Refunded" };
  });
}
`,
    },
    {
      id: "lock",
      name: "Lock the payment row",
      idea: "The second click waits. But a server that dies after the call has told nobody.",
      code: `export async function handle(db, input, outside) {
  return db.transaction(async (tx) => {
    const [payment] = await tx.query(
      "SELECT amount FROM payment WHERE id = $1 FOR UPDATE", [input.paymentId]);
    const earlier = await tx.query(
      "SELECT id FROM refund WHERE payment_id = $1", [input.paymentId]);
    if (earlier.length) return { status: 200, message: "Already refunded" };

    await outside.call("card refund", { amount: payment.amount });
    await tx.query("INSERT INTO refund (payment_id, amount) VALUES ($1, $2)",
      [input.paymentId, payment.amount]);
    return { status: 201, message: "Refunded" };
  });
}
`,
    },
    {
      id: "lock-key",
      name: "Lock and send a key",
      idea: "The key is made from the payment, so the provider knows a repeat when it sees one.",
      code: `export async function handle(db, input, outside) {
  return db.transaction(async (tx) => {
    const [payment] = await tx.query(
      "SELECT amount FROM payment WHERE id = $1 FOR UPDATE", [input.paymentId]);
    const earlier = await tx.query(
      "SELECT id FROM refund WHERE payment_id = $1", [input.paymentId]);
    if (earlier.length) return { status: 200, message: "Already refunded" };

    await outside.call("card refund",
      { key: "refund-" + input.paymentId, amount: payment.amount });
    await tx.query("INSERT INTO refund (payment_id, amount) VALUES ($1, $2)",
      [input.paymentId, payment.amount]);
    return { status: 201, message: "Refunded" };
  });
}
`,
    },
  ],
};

const dutyCode = (level: string, select: string, count: string) => `export async function handle(db, input) {
  return db.transaction(${level}async (tx) => {
    const ${count} = await tx.query(
      "${select}");
    ${count === "present" ? "if (present.length < 2)" : "if (n < 2)"} return { status: 409, message: "You are the last one here" };

    await tx.query("UPDATE duty SET present = false WHERE person = $1", [input.person]);
    return { status: 200, message: "You are off duty" };
  });
}
`;

const duty: Case = {
  id: "duty",
  name: "Someone stays on duty",
  story: "Two pharmacists are in the shop. Both press Go home.",
  setup: `CREATE TABLE duty (person text PRIMARY KEY, present boolean NOT NULL);
INSERT INTO duty VALUES ('Ines', true), ('Tom', true);`,
  rules: `-- At least one pharmacist is on duty
SELECT 'nobody is here' AS problem WHERE NOT EXISTS (SELECT 1 FROM duty WHERE present);
-- Nobody who has gone home is told to stay
SELECT request FROM answers JOIN duty ON person = input->>'person' WHERE status = 409 AND NOT present`,
  a: { requestId: "home-1", person: "Ines" },
  b: { requestId: "home-2", person: "Tom" },
  versions: [
    {
      id: "agent",
      name: "As the agent wrote it",
      idea: "Counts who is here, then signs one person off. Each request changes its own row.",
      code: dutyCode("", "SELECT count(*)::int AS n FROM duty WHERE present", "[{ n }]"),
    },
    {
      id: "own-row",
      name: "Repeatable read",
      idea: "Sounds safer. Each request still trusts a count the other one is about to change.",
      code: dutyCode('"REPEATABLE READ", ', "SELECT count(*)::int AS n FROM duty WHERE present", "[{ n }]"),
    },
    {
      id: "lock-all",
      name: "Lock everybody on duty",
      idea: "Locks the rows the decision depends on, not only the row that changes.",
      code: dutyCode("", "SELECT person FROM duty WHERE present ORDER BY person FOR UPDATE", "present"),
    },
    {
      id: "lock-repeat",
      name: "Lock and know the repeat",
      idea: "The same lock, and a person who is already off gets the same answer again.",
      code: `export async function handle(db, input) {
  return db.transaction(async (tx) => {
    const present = await tx.query(
      "SELECT person FROM duty WHERE present ORDER BY person FOR UPDATE");
    if (!present.some((p) => p.person === input.person)) {
      return { status: 200, message: "You are off duty" };
    }
    if (present.length < 2) return { status: 409, message: "You are the last one here" };

    await tx.query("UPDATE duty SET present = false WHERE person = $1", [input.person]);
    return { status: 200, message: "You are off duty" };
  });
}
`,
    },
    {
      id: "serializable",
      name: "Serializable, try again",
      idea: "No lock to forget. The database refuses one of the two, and the handler tries again.",
      code: `export async function handle(db, input) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await db.transaction("SERIALIZABLE", async (tx) => {
        const people = await tx.query("SELECT person FROM duty WHERE present");
        if (!people.some((p) => p.person === input.person)) {
          return { status: 200, message: "You are off duty" };
        }
        if (people.length < 2) return { status: 409, message: "You are the last one here" };

        await tx.query("UPDATE duty SET present = false WHERE person = $1", [input.person]);
        return { status: 200, message: "You are off duty" };
      });
    } catch (e) {
      if (e.code !== "40001" || attempt === 3) throw e;
    }
  }
}
`,
    },
  ],
};

export const CASES: Case[] = [seat, refund, duty];

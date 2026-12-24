"use client";

import { useState } from "react";

interface Groomer {
  name: string;
  bookings: number;
  revenue: number;
  rating: number;
}

type Column = keyof Groomer;

const groomers: Groomer[] = [
  { name: "Morning team", bookings: 31, revenue: 1980, rating: 4.8 },
  { name: "Afternoon team", bookings: 22, revenue: 1460, rating: 4.6 },
  { name: "Weekend team", bookings: 14, revenue: 980, rating: 4.9 },
];

function compare(a: Groomer, b: Groomer, column: Column): number {
  const left = a[column];
  const right = b[column];
  if (typeof left === "number" && typeof right === "number") return right - left;
  return String(left).localeCompare(String(right));
}

export function GroomerTable() {
  const [column, setColumn] = useState<Column>("revenue");
  const [reversed, setReversed] = useState(false);
  const sorted = [...groomers].sort((a, b) => compare(a, b, column));
  if (reversed) sorted.reverse();

  function sortBy(next: Column) {
    setReversed(next === column ? !reversed : false);
    setColumn(next);
  }

  return (
    <table>
      <thead>
        <tr>
          {(["name", "bookings", "revenue", "rating"] as Column[]).map((name) => (
            <th key={name}>
              <button onClick={() => sortBy(name)}>
                {name} {name === column ? (reversed ? "up" : "down") : ""}
              </button>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {sorted.map((groomer) => (
          <tr key={groomer.name}>
            <td>{groomer.name}</td>
            <td>{groomer.bookings}</td>
            <td>${groomer.revenue}</td>
            <td>{groomer.rating.toFixed(1)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const hours = Array.from({ length: 10 }, (_, index) => index + 8);

interface Cell {
  day: string;
  hour: number;
  bookings: number;
}

function sampleCells(): Cell[] {
  return days.flatMap((day, dayIndex) =>
    hours.map((hour) => ({ day, hour, bookings: day === "Sun" ? 0 : (hour * (dayIndex + 3)) % 6 })),
  );
}

function shade(bookings: number): string {
  const steps = ["#f8fafc", "#e0e7ff", "#c7d2fe", "#a5b4fc", "#818cf8", "#6366f1"];
  return steps[Math.min(bookings, steps.length - 1)];
}

export function HeatMap() {
  const cells = sampleCells();

  return (
    <table className="heat-map">
      <caption>Busy hours</caption>
      <thead>
        <tr>
          <th />
          {hours.map((hour) => (
            <th key={hour}>{hour}:00</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {days.map((day) => (
          <tr key={day}>
            <th>{day}</th>
            {cells
              .filter((cell) => cell.day === day)
              .map((cell) => (
                <td key={cell.hour} style={{ background: shade(cell.bookings) }}>
                  {cell.bookings || ""}
                </td>
              ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

'use client';

import { useState } from 'react';
import { formatNight } from '../shared/domain';

const ZONES = ['America/Los_Angeles', 'America/New_York', 'Europe/London', 'Asia/Tokyo'];
const NIGHT = '2027-07-09';

const faulty = (date: string, timeZone: string) =>
  new Intl.DateTimeFormat('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone }).format(new Date(date));

export function FieldReport() {
  const [zone, setZone] = useState(ZONES[0]);
  return (
    <>
      <div className="bar">
        <label>
          Phone time zone
          <select value={zone} onChange={(e) => setZone(e.target.value)}>
            {ZONES.map((z) => (
              <option key={z}>{z}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Camper sees for {NIGHT}</th>
              <th>Why</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                Faulty: <code>new Date(night)</code>, shown in the phone&rsquo;s zone
              </td>
              <td className={faulty(NIGHT, zone) === formatNight(NIGHT) ? 'good' : 'sold'}>{faulty(NIGHT, zone)}</td>
              <td>A bare date is read as midnight UTC, which is still the evening before west of London.</td>
            </tr>
            <tr>
              <td>
                Shipped: <code>formatNight(night)</code>
              </td>
              <td className="good">{formatNight(NIGHT)}</td>
              <td>A night is a calendar date. It is read and shown in UTC, so the zone cannot move it.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>The website and the app import the same function, and a test holds it in place.</p>
    </>
  );
}

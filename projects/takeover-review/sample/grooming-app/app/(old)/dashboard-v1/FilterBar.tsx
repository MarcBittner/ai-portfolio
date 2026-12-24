import type { Filter, Range } from "./types";

const ranges: Range[] = ["day", "week", "month"];
const allSpecies = ["dog", "cat", "rabbit"];
const groomers = ["Everyone", "Morning team", "Afternoon team"];

interface Props {
  filter: Filter;
  onChange: (filter: Filter) => void;
}

export function FilterBar({ filter, onChange }: Props) {
  function toggleSpecies(species: string) {
    const selected = filter.species.includes(species)
      ? filter.species.filter((item) => item !== species)
      : [...filter.species, species];
    onChange({ ...filter, species: selected });
  }

  return (
    <div className="filter-bar">
      <label>
        Range
        <select value={filter.range} onChange={(event) => onChange({ ...filter, range: event.target.value as Range })}>
          {ranges.map((range) => (
            <option key={range}>{range}</option>
          ))}
        </select>
      </label>
      <label>
        Groomer
        <select
          value={filter.groomer ?? "Everyone"}
          onChange={(event) =>
            onChange({ ...filter, groomer: event.target.value === "Everyone" ? null : event.target.value })
          }
        >
          {groomers.map((groomer) => (
            <option key={groomer}>{groomer}</option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend>Species</legend>
        {allSpecies.map((species) => (
          <label key={species}>
            <input
              type="checkbox"
              checked={filter.species.includes(species)}
              onChange={() => toggleSpecies(species)}
            />
            {species}
          </label>
        ))}
      </fieldset>
    </div>
  );
}

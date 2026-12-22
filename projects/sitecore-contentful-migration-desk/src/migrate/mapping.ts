import type { Decisions, MappingRow, SitecoreFieldType, TargetType } from '../shared/types.js';
import { templates } from '../source/export.js';

const OPTIONS: Record<SitecoreFieldType, TargetType[]> = {
  'Single-Line Text': ['Symbol'],
  'Rich Text': ['RichText', 'Symbol'],
  Image: ['Asset', 'Symbol'],
  'General Link': ['Link', 'Symbol'],
  Multilist: ['EntryLinks', 'Symbol'],
  Droplist: ['Symbol', 'Omit'],
  Date: ['Date', 'Symbol'],
};

// A Droplist has no single obvious Contentful equivalent, so a person decides.
const proposed = (type: SitecoreFieldType): TargetType | null => (type === 'Droplist' ? null : OPTIONS[type][0]);

export const mappingRows = (decisions: Decisions): MappingRow[] =>
  templates.flatMap((t) =>
    t.fields.map((f) => {
      const key = `${t.name}.${f.name}`;
      return {
        key,
        template: t.name,
        field: f.name,
        sitecoreType: f.type,
        target: decisions.types[key] ?? proposed(f.type),
        options: OPTIONS[f.type],
      };
    }),
  );

export const fits = (row: MappingRow): boolean =>
  row.target !== null && (row.target === OPTIONS[row.sitecoreType][0] || row.target === 'Omit' || row.sitecoreType === 'Droplist');

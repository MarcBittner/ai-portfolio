import type { Document } from '@contentful/rich-text-types';

export type Locale = 'en-US' | 'fr-FR';
export const LOCALES: Locale[] = ['en-US', 'fr-FR'];
export const DEFAULT_LOCALE: Locale = 'en-US';

export type SitecoreFieldType =
  | 'Single-Line Text'
  | 'Rich Text'
  | 'Image'
  | 'General Link'
  | 'Multilist'
  | 'Droplist'
  | 'Date';

export interface SitecoreTemplate {
  name: string;
  fields: { name: string; type: SitecoreFieldType; required?: boolean; shared?: boolean }[];
}

export interface ImageValue {
  mediaId: string;
  file: string;
  alt: string;
}

export interface LinkValue {
  text: string;
  linktype: 'internal' | 'external';
  id?: string;
  url?: string;
}

export type FieldValue = string | string[] | ImageValue | LinkValue;

export interface SitecoreItem {
  id: string;
  path: string;
  template: string;
  versions: Partial<Record<Locale, Record<string, FieldValue>>>;
  renderings?: { placeholder: string; component: string; datasource: string }[];
}

export type TargetType = 'Symbol' | 'RichText' | 'Asset' | 'Link' | 'EntryLinks' | 'Date' | 'Omit';

export interface Decisions {
  types: Record<string, TargetType>;
  redirects: Record<string, string>;
  alt: Record<string, string>;
  fallback: Record<string, boolean>;
}

export const emptyDecisions = (): Decisions => ({ types: {}, redirects: {}, alt: {}, fallback: {} });

export interface EntryLink {
  sys: { type: 'Link'; linkType: 'Entry' | 'Asset'; id: string };
}

export interface CtaValue {
  text: string;
  url?: string;
  entry?: EntryLink;
}

export type TargetValue = string | Document | EntryLink | EntryLink[] | CtaValue;

export interface Entry {
  sys: { id: string; contentType: string };
  fields: Record<string, Partial<Record<Locale, TargetValue>>>;
}

export interface Asset {
  sys: { id: string };
  fields: { title: string; description: string; file: string };
}

export interface ContentType {
  id: string;
  name: string;
  displayField: string;
  fields: { id: string; name: string; type: string; linkType?: string; required: boolean; localized: boolean }[];
}

export interface Check {
  id: string;
  title: string;
  given: string;
  passed: boolean;
  problems: Problem[];
}

export interface Problem {
  message: string;
  fix?:
    | { kind: 'redirect'; key: string; options: { id: string; label: string }[] }
    | { kind: 'alt'; key: string }
    | { kind: 'fallback'; key: string }
    | { kind: 'type'; key: string };
}

export interface MappingRow {
  key: string;
  template: string;
  field: string;
  sitecoreType: SitecoreFieldType;
  target: TargetType | null;
  options: TargetType[];
}

export interface PageResult {
  id: string;
  path: string;
  locale: Locale;
  route: string;
  differences: string[];
}

export interface RunResult {
  contentTypes: ContentType[];
  entries: Entry[];
  assets: Asset[];
  mapping: MappingRow[];
  checks: Check[];
  pages: PageResult[];
  notes: string[];
}

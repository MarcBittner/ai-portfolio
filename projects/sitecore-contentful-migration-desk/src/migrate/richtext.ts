import { BLOCKS, INLINES, MARKS, type Document } from '@contentful/rich-text-types';
import { HTMLElement, NodeType, parse, type Node } from 'node-html-parser';

export interface Resolved {
  entryId?: string;
  problem?: string;
}

export interface Conversion {
  document: Document;
  unwrapped: string[];
}

const BLOCK_TAGS: Record<string, string> = {
  p: BLOCKS.PARAGRAPH,
  h2: BLOCKS.HEADING_2,
  h3: BLOCKS.HEADING_3,
  h4: BLOCKS.HEADING_4,
  ul: BLOCKS.UL_LIST,
  ol: BLOCKS.OL_LIST,
};

const MARK_TAGS: Record<string, string> = { strong: MARKS.BOLD, b: MARKS.BOLD, em: MARKS.ITALIC, i: MARKS.ITALIC };

type Out = Record<string, unknown>;

export function htmlToRichText(html: string, resolve: (guid: string) => Resolved): Conversion {
  const unwrapped: string[] = [];

  const inline = (node: Node, marks: { type: string }[]): Out[] => {
    if (node.nodeType === NodeType.TEXT_NODE) {
      const value = (node as unknown as { text: string }).text;
      return value ? [{ nodeType: 'text', value, marks, data: {} }] : [];
    }
    if (!(node instanceof HTMLElement)) return [];
    const tag = node.rawTagName.toLowerCase();
    if (MARK_TAGS[tag]) return node.childNodes.flatMap((c) => inline(c, [...marks, { type: MARK_TAGS[tag] }]));
    if (tag === 'a') {
      const href = node.getAttribute('href') ?? '';
      const content = node.childNodes.flatMap((c) => inline(c, marks));
      const internal = /^~\/link\.aspx\?_id=(\{[0-9A-F-]+\})$/i.exec(href);
      if (!internal) return [{ nodeType: INLINES.HYPERLINK, data: { uri: href }, content }];
      const { entryId } = resolve(internal[1]);
      if (!entryId) return content;
      return [
        {
          nodeType: INLINES.ENTRY_HYPERLINK,
          data: { target: { sys: { type: 'Link', linkType: 'Entry', id: entryId } } },
          content,
        },
      ];
    }
    unwrapped.push(tag);
    return node.childNodes.flatMap((c) => inline(c, marks));
  };

  const block = (el: HTMLElement): Out => {
    const tag = el.rawTagName.toLowerCase();
    const nodeType = BLOCK_TAGS[tag] ?? BLOCKS.PARAGRAPH;
    if (!BLOCK_TAGS[tag]) unwrapped.push(tag);
    if (tag === 'ul' || tag === 'ol') {
      return {
        nodeType,
        data: {},
        content: el.childNodes
          .filter((c): c is HTMLElement => c instanceof HTMLElement)
          .map((li) => ({
            nodeType: BLOCKS.LIST_ITEM,
            data: {},
            content: [{ nodeType: BLOCKS.PARAGRAPH, data: {}, content: li.childNodes.flatMap((c) => inline(c, [])) }],
          })),
      };
    }
    return { nodeType, data: {}, content: el.childNodes.flatMap((c) => inline(c, [])) };
  };

  const content = parse(html)
    .childNodes.filter((c): c is HTMLElement => c instanceof HTMLElement)
    .map(block);
  return { document: { nodeType: BLOCKS.DOCUMENT, data: {}, content } as unknown as Document, unwrapped };
}

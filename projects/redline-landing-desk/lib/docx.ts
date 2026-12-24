import { strToU8, zipSync } from "fflate";
import { compareDocs } from "./engine/compare";
import type { Doc, Seg } from "./engine/types";

const xml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
const W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"';

/** `after` as a Word file in which every difference from `before` is a tracked change that can be accepted or rejected. */
export function trackedDocx(title: string, before: Doc, after: Doc, when: Date): Uint8Array {
  let id = 0;
  const mark = () => `w:id="${++id}" w:author="Redline desk" w:date="${when.toISOString().slice(0, 19)}Z"`;
  const run = (s: string, bold: boolean, del: boolean) => {
    const tag = del ? "w:delText" : "w:t";
    const body = s.split("\n").map((l) => `<${tag} xml:space="preserve">${xml(l)}</${tag}>`).join("<w:br/>");
    return `<w:r>${bold ? "<w:rPr><w:b/></w:rPr>" : ""}${body}</w:r>`;
  };
  const seg = ({ t, s }: Seg, bold = false) =>
    !s ? "" : t === "same" ? run(s, bold, false) : t === "ins" ? `<w:ins ${mark()}>${run(s, bold, false)}</w:ins>` : `<w:del ${mark()}>${run(s, bold, true)}</w:del>`;

  const paras = compareDocs(before, after).map((p) => {
    const whole: Seg["t"] = p.state === "added" ? "ins" : p.state === "deleted" ? "del" : "same";
    const number: Seg[] = whole !== "same" || p.number === p.oldNumber
      ? [{ t: whole, s: p.number || p.oldNumber }] : [{ t: "del", s: p.oldNumber }, { t: "ins", s: p.number }];
    const bold = p.depth === 1;
    const numbered = Boolean(p.number || p.oldNumber);
    const breakMark = whole === "same" ? "" : `<w:rPr><w:${whole} ${mark()}/></w:rPr>`;
    return `<w:p><w:pPr>${numbered ? '<w:tabs><w:tab w:val="left" w:pos="850"/></w:tabs>' : ""}<w:spacing w:after="140"/>${numbered ? '<w:ind w:left="850" w:hanging="850"/>' : ""}${breakMark}</w:pPr>` +
      number.map((s) => seg(s, bold)).join("") + (numbered ? seg({ t: whole, s: " " }) + "<w:r><w:tab/></w:r>" : "") +
      seg({ t: whole, s: p.heading }, true) + p.segs.map((s) => seg(s)).join("") + "</w:p>";
  });
  const part = (s: string) => strToU8(HEAD + s);
  return zipSync({
    "[Content_Types].xml": part('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'),
    "_rels/.rels": part('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'),
    "word/document.xml": part(`<w:document ${W}><w:body><w:p><w:pPr><w:spacing w:after="240"/></w:pPr><w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr><w:t>${xml(title)}</w:t></w:r></w:p>${paras.join("")}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>`),
  });
}

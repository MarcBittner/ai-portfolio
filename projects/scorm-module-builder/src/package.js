import { readFileSync } from "node:fs";
import { cues, toVtt } from "./storyboard.js";

const asset = (name) => readFileSync(new URL(`../public/sco/${name}`, import.meta.url), "utf8");

export const escapeXml = (value) =>
  String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" })[c]);

export function manifest(module, paths) {
  const scorm2004 = module.standard === "2004";
  const title = escapeXml(module.title);
  const namespaces = scorm2004
    ? 'xmlns="http://www.imsglobal.org/xsd/imscp_v1p1" xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_v1p3"'
    : 'xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2" xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2"';
  return `<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="module" version="1.0" ${namespaces}>
  <metadata><schema>ADL SCORM</schema><schemaversion>${scorm2004 ? "2004 4th Edition" : "1.2"}</schemaversion></metadata>
  <organizations default="org">
    <organization identifier="org">
      <title>${title}</title>
      <item identifier="item1" identifierref="sco1">
        <title>${title}</title>${scorm2004 ? "" : `\n        <adlcp:masteryscore>${module.pass}</adlcp:masteryscore>`}
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="sco1" type="webcontent" ${scorm2004 ? "adlcp:scormType" : "adlcp:scormtype"}="sco" href="index.html">
${paths.map((p) => `      <file href="${escapeXml(p)}"/>`).join("\n")}
    </resource>
  </resources>
</manifest>
`;
}

export function buildPackage(module) {
  const data = { ...module, slides: module.slides.map((s) => ({ ...s, cues: cues(s.narration) })) };
  const json = JSON.stringify(data).replace(/</g, "\\u003c");
  const index = asset("index.html")
    .replace("__TITLE__", () => escapeXml(module.title))
    .replace("__STYLE__", () => asset("style.css"))
    .replace("__DATA__", () => json)
    .replace("__PLAYER__", () => asset("player.js"));
  const transcript = `<!doctype html><html lang="en"><meta charset="utf-8"><title>Transcript: ${escapeXml(module.title)}</title>
<h1>Transcript: ${escapeXml(module.title)}</h1>
${module.slides.map((s) => `<h2>${escapeXml(s.title)}</h2><p>${escapeXml(s.narration)}</p>${s.alt ? `<p>Graphic: ${escapeXml(s.alt)}</p>` : ""}`).join("\n")}
</html>
`;
  const files = { "index.html": index, "transcript.html": transcript };
  module.slides.forEach((s, i) => (files[`captions/slide-${i + 1}.vtt`] = toVtt(s.narration)));
  return { "imsmanifest.xml": manifest(module, Object.keys(files)), ...files };
}

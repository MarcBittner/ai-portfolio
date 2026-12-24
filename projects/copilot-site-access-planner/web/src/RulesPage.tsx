import { Days } from "./App";
import { LARGE_SITE, type Assumptions } from "./engine/plan";

const ROWS: [keyof Assumptions, string][] = [
  ["signoff", "Site owner signs off a change of access"],
  ["signoffNoOwner", "The same when the site has no active owner"],
  ["hide", "Hiding a site reaches Copilot"],
  ["hideLarge", `The same for a site over ${LARGE_SITE.toLocaleString("en-US")} items`],
  ["label", "Label and Copilot DLP rule take hold"],
];

export function RulesPage({ assume, set }: { assume: Assumptions; set: (a: Assumptions) => void }) {
  return (
    <>
      <section>
        <h2>Days each control needs</h2>
        <p>These are planning assumptions. Put in your own and the advice is worked out again.</p>
        {ROWS.map(([k, text]) => <label key={k} className="assume"><Days label={text} value={assume[k]} set={(n) => set({ ...assume, [k]: n })} /> {text}</label>)}
      </section>
      <section>
        <h2>How the advice is chosen</h2>
        <p>Every combination of the six controls is applied to a copy of the site and measured. The first difference in this order decides:</p>
        <ol>
          <li>Fewest wrong answers from Copilot, for today's files and the next file saved in the same place</li>
          <li>Fewest people locked out of work they do</li>
          <li>Fewest wrong people who can still open a file by hand, live links included</li>
          <li>Fewest people who lose Copilot on their own files</li>
          <li>Fewest controls, then fewest steps</li>
        </ol>
        <p>If the best set comes too late for the license date, the best set that is in time becomes the stopgap.</p>
      </section>
      <section>
        <h2>How each control is taken to work</h2>
        <ul>
          <li><b>Restricted Content Discovery</b> hides a SharePoint site from Copilot and organization-wide search. Permissions stay. Since a change rolled out from July to September 2026 it also covers files a person used recently. It is not available for OneDrive.</li>
          <li><b>Restricted access control</b> needs a person to be in the group and to hold a permission. It overrides grants, it does not remove them.</li>
          <li><b>Folders and files with their own permissions</b> do not follow a change at site level.</li>
          <li><b>An organization link</b> gives access to people who used it. Copilot is taken to find the file for them only. Making a link gives the file or folder its own copy of the permissions, so later changes at site level do not reach it. An anyone link counts as live exposure, not as a named reader.</li>
          <li><b>The label</b> works through a DLP rule on the Copilot location that stops processing of labeled files. Copilot can still name the file.</li>
          <li><b>Site owners</b> with Full Control are never counted as wrong readers.</li>
        </ul>
        <p>Checked against public descriptions in December 2026. Test in your own tenant before relying on them. Not covered: encryption rights on labels, private and shared channels, agents, mail, and sites that already carry one of the two restrictions.</p>
      </section>
    </>
  );
}

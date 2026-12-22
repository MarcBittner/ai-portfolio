import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { Answer } from "./Answer";

it("shows the stale-data warning and who answered", () => {
  const html = renderToStaticMarkup(
    <Answer
      result={{
        answer: "a", source: "rules", citations: [], account: null, draft: null,
        warnings: ["bank_feed is 3 days old"], trace: [],
      }}
    />,
  );
  expect(html).toContain("Stale data: bank_feed is 3 days old");
  expect(html).toContain("Answered by: rules");
});

import assert from "node:assert/strict";
import { renderToStaticMarkup } from "react-dom/server";
import { ErrorSummary, Field, STEPS, fieldLabel, stepOf } from "../src/form.jsx";

const email = STEPS[0].fields.find((f) => f.name === "email");
const html = (node) => renderToStaticMarkup(node);

describe("application form", () => {
  it("ties a label and an error message to the input", () => {
    const out = html(<Field field={email} value="nope" error="Enter an email address." onChange={() => {}} />);
    assert.match(out, /<label for="f-email">Email address<\/label>/);
    assert.match(out, /aria-invalid="true"/);
    assert.match(out, /aria-describedby="f-email-error"/);
    assert.match(out, /id="f-email-error"/);
  });

  it("groups document checkboxes under a legend", () => {
    const out = html(<Field field={STEPS[2].fields[0]} value={["green_card"]} onChange={() => {}} documents={[{ key: "green_card", label: "Card" }]} />);
    assert.match(out, /<fieldset[^>]*><legend>/);
    assert.match(out, /checked=""/);
  });

  it("announces an error summary that links to each field", () => {
    const out = html(<ErrorSummary errors={[{ field: "email", message: "Enter an email address." }]} />);
    assert.match(out, /role="alert"/);
    assert.match(out, /href="#f-email"/);
  });

  it("knows which step a question belongs to", () => {
    assert.equal(stepOf("resident_since"), 1);
    assert.equal(fieldLabel("date_of_birth"), "Date of birth");
  });

  it("asks about a trip only after a yes", () => {
    const trip = STEPS[1].fields.find((f) => f.name === "trip_explanation");
    assert.equal(trip.when({ long_trip: "no" }), false);
    assert.equal(trip.when({ long_trip: "yes" }), true);
  });
});

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { App } from "./App";

it("says on the first screen who it is for and what to press", () => {
  const page = renderToStaticMarkup(createElement(App));
  for (const text of ["For the technical lead", "Load the Hand tracking bench log", "Numbers behind Hand tracking", "100%", "33% if every open idea is built as drawn"]) {
    expect(page).toContain(text);
  }
});

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { audit } from "../a11y";
import { Button, Dialog, Tabs, TextField } from "../ds";
import { STORIES } from "../stories";

afterEach(cleanup);

const run = async (id: string, broken: boolean) => {
  const story = STORIES.find((s) => s.id === id)!;
  const { container } = render(<div>{story.render(broken)}</div>);
  return audit(container, { contrast: false });
};

describe("design system accessibility", () => {
  it("icon-only button is named; the hand-written one is flagged", async () => {
    expect(await run("button-icon", false)).toEqual([]);
    expect((await run("button-icon", true)).map((f) => f.rule)).toContain("button-name");
  });

  it("text field is labelled; the placeholder-only input is flagged", async () => {
    expect(await run("textfield", false)).toEqual([]);
    expect((await run("textfield", true)).map((f) => f.rule)).toContain("label");
  });

  it("text field links its error with aria-describedby", () => {
    render(<TextField label="Email" error="Enter a valid address." />);
    const input = screen.getByLabelText("Email");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(input.getAttribute("aria-describedby")!)?.textContent).toBe(
      "Enter a valid address.",
    );
  });

  it("button label becomes the accessible name when there is no text", () => {
    render(<Button label="Delete row" />);
    expect(screen.getByRole("button", { name: "Delete row" })).toBeTruthy();
  });
});

describe("keyboard behaviour", () => {
  it("tabs move with arrow keys and keep one tab stop", () => {
    render(
      <Tabs
        label="T"
        tabs={[
          { id: "a", label: "A", panel: <p>pa</p> },
          { id: "b", label: "B", panel: <p>pb</p> },
        ]}
      />,
    );
    const a = screen.getByRole("tab", { name: "A" });
    fireEvent.keyDown(a, { key: "ArrowRight" });
    const b = screen.getByRole("tab", { name: "B" });
    expect(b.getAttribute("aria-selected")).toBe("true");
    expect(b.tabIndex).toBe(0);
    expect(a.tabIndex).toBe(-1);
    expect(screen.getByText("pb")).toBeTruthy();
  });

  it("dialog moves focus in, closes on Escape", async () => {
    let closed = false;
    render(
      <Dialog title="Rename" onClose={() => (closed = true)}>
        <Button>Save</Button>
      </Dialog>,
    );
    await waitFor(() => expect(document.activeElement?.textContent).toBe("Save"));
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    expect(closed).toBe(true);
    expect(screen.getByRole("dialog").getAttribute("aria-modal")).toBe("true");
  });
});

describe("release gate tab", () => {
  it("holds a candidate that swaps in the unlabelled input and ships the clean one", async () => {
    const { Gate } = await import("../Gate");
    render(<Gate />);
    fireEvent.click(screen.getByRole("button", { name: "Run release gate" }));
    await waitFor(() => expect(screen.getByTestId("gate-result").textContent).toContain("ship"));
    fireEvent.click(screen.getByLabelText(/TextField: label, hint, error: use the hand-written/));
    fireEvent.click(screen.getByRole("button", { name: "Run release gate" }));
    await waitFor(() => expect(screen.getByTestId("gate-result").textContent).toContain("hold"));
    expect(screen.getByTestId("gate-result").textContent).toContain("label");
  });
});

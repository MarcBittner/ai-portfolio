import { fireEvent, render, screen } from "@testing-library/react";
import App from "./App";

describe("workbench", () => {
  it("generates usage code from the playground props", () => {
    render(<App />);
    fireEvent.change(screen.getByLabelText(/^Variant/), { target: { value: "danger" } });
    expect(screen.getByTestId("usage")).toHaveTextContent('variant="danger"');
  });

  it("blocks publishing on the off-brand theme and allows it after a safe change", () => {
    render(<App />);
    fireEvent.click(screen.getByRole("tab", { name: /Tokens/ }));
    fireEvent.click(screen.getByRole("button", { name: "off-brand" }));
    fireEvent.click(screen.getByRole("tab", { name: /Quality gate/ }));
    expect(screen.getByRole("button", { name: "Publish theme" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Blocked");

    fireEvent.click(screen.getByRole("tab", { name: /Tokens/ }));
    fireEvent.click(screen.getByRole("button", { name: "dark" }));
    fireEvent.click(screen.getByRole("tab", { name: /Quality gate/ }));
    const publish = screen.getByRole("button", { name: "Publish theme" });
    expect(publish).toBeEnabled();
    fireEvent.click(publish);
    expect(screen.getByRole("status")).toHaveTextContent("minor");
  });
});

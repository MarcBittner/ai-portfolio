// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type Interaction } from "./api";
import { ContractForm } from "./kit/ContractForm";
import { contrast, themeChecks } from "./theme";

afterEach(cleanup);

const price: Interaction = {
  id: "price.check", title: "Check a price", kind: "immediate",
  fields: [{ name: "quantity", label: "Quantity", type: "integer", min: 1, max: 180 }],
};

describe("brand checks", () => {
  it("measures contrast as WCAG does", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 1);
  });
  it("rejects a pale brand colour", () => {
    const checks = themeChecks({
      primary: "#ffd54a", secondary: "#000000", background: "#ffffff", radius: 4, font: "sans", density: "compact",
    });
    expect(checks.map((c) => c.ok)).toEqual([false, false, true]);
  });
});

describe("contract form", () => {
  it("sends typed values", async () => {
    const submit = vi.fn().mockResolvedValue({ status: "done", message: "ok then" });
    render(<ContractForm interaction={price} submit={submit} />);
    fireEvent.click(screen.getByRole("button", { name: "Check a price" }));
    await waitFor(() => expect(screen.getByText("ok then")).toBeTruthy());
    expect(submit).toHaveBeenCalledWith({ quantity: 30 });
  });
  it("shows the server's error on its field and focuses it", async () => {
    const submit = vi.fn().mockRejectedValue(new ApiError("Quantity is too large.", "quantity"));
    render(<ContractForm interaction={price} submit={submit} />);
    fireEvent.click(screen.getByRole("button", { name: "Check a price" }));
    const field = screen.getByLabelText("Quantity");
    await waitFor(() => expect(field.getAttribute("aria-invalid")).toBe("true"));
    expect(document.activeElement).toBe(field);
  });
});

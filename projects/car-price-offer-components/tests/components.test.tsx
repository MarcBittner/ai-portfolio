/** @jest-environment jsdom */
import { fireEvent, render, screen } from "@testing-library/react";
import { OfferCard } from "../src/components/OfferCard";
import { PriceCurve } from "../src/components/PriceCurve";
import { ErrorNotice } from "../src/components/States";

const offer = { id: "x", dealer: "Example Motors", miles: 7, price: 29500, memberPrice: 29000, rating: "GREAT" as const, underMsrp: 1000, published: false };

test("OfferCard shows the member price, rating and save action", () => {
  const onSave = jest.fn();
  render(<OfferCard offer={offer} onSave={onSave} />);
  expect(screen.getByText("$29,000")).toBeTruthy();
  expect(screen.getByText("Great price")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Save offer" }));
  expect(onSave).toHaveBeenCalledTimes(1);
});

test("PriceCurve has an empty state", () => {
  render(<PriceCurve bins={[]} sales={0} markers={[]} />);
  expect(screen.getByText("No local sales to chart yet.")).toBeTruthy();
});

test("ErrorNotice offers a retry", () => {
  const retry = jest.fn();
  render(<ErrorNotice message="Prices did not load." onRetry={retry} />);
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalled();
});

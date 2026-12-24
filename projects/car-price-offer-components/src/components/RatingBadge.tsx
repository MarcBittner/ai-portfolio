import type { Rating } from "../shared/types";

const text: Record<Rating, string> = { GREAT: "Great price", FAIR: "Fair price", ABOVE: "Above market" };

export const RatingBadge = ({ rating }: { rating: Rating }) => (
  <span className={`badge ${rating.toLowerCase()}`}>{text[rating]}</span>
);

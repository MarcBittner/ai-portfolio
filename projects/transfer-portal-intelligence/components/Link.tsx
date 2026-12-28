import NextLink from "next/link";
import type { ComponentProps } from "react";

/** Every screen is built for one visitor, so fetching the links of a page ahead of time only costs the server dozens of page builds. */
export default function Link(props: ComponentProps<typeof NextLink>) {
  return <NextLink prefetch={false} {...props} />;
}

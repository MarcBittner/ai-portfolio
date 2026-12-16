type Tab = "catalog" | "inventory" | "platform";

const STEPS: Record<Tab, string[]> = {
  catalog: [
    "Press Publish whole catalog. Four queues fill; watch each marketplace's rate limit slow its own lane.",
    "Open the red Tallowpost cell on Ceramic Table Lamp. Press Suggest fix, then Apply and retry.",
    "Open Hand-Woven Cotton Dish Towel Set and try Submit a bad fix: the channel's rules refuse it.",
    "Select Walnut Floor Lamp, change the price and press Save: one edit reaches all four channels.",
  ],
  inventory: [
    "Press Run order burst: 21 units are ordered against 10 in stock from two channels. Stock never goes below 0.",
    "Send signed order, then Send the same event again: the second is a duplicate and changes nothing.",
    "Send with bad signature: it is refused with 401.",
    "Press Simulate a channel-side sale to make a listing drift, then Repair drift to re-publish the listings that no longer match the platform.",
  ],
  platform: [
    "Read the generated Terraform, Kubernetes and CI files for the channel-worker service.",
    "Check publish latency and the error budget: the SLO counts slow publishes as bad events.",
  ],
};

export function TryBox({ tab }: { tab: Tab }) {
  return (
    <aside className="try" data-t="try">
      <strong>Try this (about 3 minutes)</strong>
      <ol>
        {STEPS[tab].map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ol>
    </aside>
  );
}

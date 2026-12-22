import { Editor } from "@/components/Editor";
import { store } from "@/lib/store";

export const dynamic = "force-dynamic";

export default function Page() {
  return <Editor initial={store().draft()} initialEpisodes={store().episodes().length} />;
}

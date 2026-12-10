import { runEval } from "@/lib/evalset";
import Desk from "./desk";

export default function Page() {
  return <Desk evaluation={runEval()} />;
}

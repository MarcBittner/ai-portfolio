import { App } from "aws-cdk-lib";
import { TurnoverDeskStack } from "./stack.ts";

new TurnoverDeskStack(new App(), "TurnoverDesk");

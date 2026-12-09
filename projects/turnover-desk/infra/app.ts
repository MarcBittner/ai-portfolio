import { writeFileSync } from "node:fs";
import { App, DefaultStackSynthesizer } from "aws-cdk-lib";
import { Code } from "aws-cdk-lib/aws-lambda";
import { TurnoverDeskStack } from "./stack.ts";

// Writes the template shown on the live page. Inline code keeps it asset-free; `cdk deploy` uses dist/lambda.
const app = new App();
const stack = new TurnoverDeskStack(app, "TurnoverDesk", {
  code: Code.fromInline("// bundled handler: dist/lambda"),
  synthesizer: new DefaultStackSynthesizer({ generateBootstrapVersionRule: false }),
});
writeFileSync("docs/template.json", JSON.stringify(app.synth().getStackByName(stack.stackName).template, null, 1) + "\n");

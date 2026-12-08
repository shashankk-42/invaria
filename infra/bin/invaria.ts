import { App } from "aws-cdk-lib";
import { InvariaStack } from "../lib/invaria-stack.js";

const app = new App();
new InvariaStack(app, "InvariaPilot", {
  env: { account: "523614425700", region: "ap-southeast-2" },
});

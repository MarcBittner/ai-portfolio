# cdk-govcloud-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cdk-govcloud-gate-demo.tanglement.dev

![deploy gate screen with open findings](docs/screenshot.png)

A team that runs its systems on AWS has to move them into GovCloud, the restricted part of AWS used for defense work, and show an assessor that data is protected. This demo reads the infrastructure code before anything is deployed. It lists what would fail in GovCloud, which security controls are not met, and what the setup costs each month. The platform, its data and the prices are invented.

## Try it

1. Read the four tiles. **Deploy gate** says **Blocked**, with 3 GovCloud blockers and 8 control gaps.
2. Next to **CloudFront is not offered inside GovCloud**, press **Apply fix**. The blocker count drops to 2.
3. Press **Apply all fixes**. **Deploy gate** says **Passes**, every control reads **met**, and the cost tile shows the change against the starting stack.
4. Press **Download evidence CSV** to get one row per control with its status and a fingerprint of the checked template.
5. Under **Check your own template**, press **Check template**. The one unprotected bucket in the box is blocked and listed.

## Why it is built this way

- The check reads the CloudFormation that CDK produces, not the Python source, so it judges what would actually be deployed. It works for any CDK language and for hand-written JSON templates.
- Rules are plain code with fixed answers. A release gate has to give the same result every run and be explainable to an assessor.
- The same check runs as a build step: `python -m stackgate cdk.out/Stack.template.json` exits 1 while a blocker or control gap is open.
- The server does not run CDK. The templates are synthesized ahead of time, one per fix, and a test fails if the combined result differs from what CDK itself produces.

## Technical details

- Python 3.11, AWS CDK v2 (`infra/telemetry_stack.py`: VPC, RDS, S3, IAM, EKS, load balancer, CloudFront), FastAPI, one HTML page.
- `src/stackgate/rules.py` holds the rules, the NIST SP 800-171 Rev. 2 control numbers and the sample prices. `stack.py` merges the single-fix templates.
- Tests cover every rule being raised and closed, cost movement, template agreement with CDK (needs Node), the API, bad uploads and the build step exit code.
- Not included: a real AWS account or deploy, a full 800-171 assessment (only the eight controls shown, and only what a template can show), a complete list of GovCloud service limits, and live AWS pricing.

Run it:

```sh
pip install -e ".[dev]" && uvicorn stackgate.app:app --port 8080
```

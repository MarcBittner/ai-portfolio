# cloud-practice-deal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cloud-practice-deal-desk-demo.tanglement.dev

![deal desk screen](docs/screenshot.png)

A leader of a cloud services practice has to answer three things before a proposal goes out: does the design meet our standards, who will deliver it, and do we have the hours. This desk answers them in one place. It reviews each proposed design, staffs it with solution architects without overbooking anyone, shows where to hire, and drafts the opening of the proposal. All clients, people and prices are invented.

## Try it

1. Press **Reset sample data**. Six opportunities appear with pipeline, win rate and team utilization. **Northwind Freight** is open with three **blocker** findings, and **Send proposal** is greyed out.
2. Press **Use reference architecture**. The Terraform is replaced by the practice's standard design and the review reads **Passes all 11 reference architecture standards.** You can also fix the lines by hand and press **Review design**.
3. Under **Staffing**, choose **Priya Raman** for Hybrid cloud, **Elena Petrova** for Infrastructure-as-Code and **Hannah Okafor** for Security. The proposal box reads **Ready to send.** and each person's booked hours go up.
4. Press **Draft proposal summary**, then **Send proposal**. The stage becomes **Proposal sent** and nothing is emailed.
5. Look at **Hiring gaps** at the bottom. Harbor Mutual now needs Hybrid cloud and VMware hours that nobody has free.

## Why it is built this way

- One gate joins the three answers. A proposal cannot be sent with an open blocker or an empty role, and the API enforces that, not only the button.
- The design review is plain rules over the Terraform, not a model. The same file always gets the same findings, and each finding names the resource and the change.
- An architect cannot be booked past their free hours. When nobody can take a role it shows as a hiring gap instead of being hidden by overtime.
- A language model may write the proposal summary, and code checks it: client, duration and price must be there, and savings claims or guarantees are rejected. A failed draft gives a fixed template and the screen says so.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API), one HTML page with plain JavaScript, one Docker image.
- The review reads top-level Terraform blocks with a small parser. It covers the AWS resources in the sample designs and is not a full HCL parser or a replacement for a policy scanner.
- State is kept in memory, resets on restart and is shared by visitors.
- Tests: each standard is shown to catch its fault, every reference design passes, the send gate and capacity limits hold, and the draft check rejects invented claims.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, Azure or Google Cloud rules, `terraform plan`, CRM sync.

```sh
docker build -t cloud-practice-deal-desk . && docker run -p 8080:8080 cloud-practice-deal-desk
```

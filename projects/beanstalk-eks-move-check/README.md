# What quietly stops working when a .NET service moves from Elastic Beanstalk to EKS

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://beanstalk-eks-move-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/en-us/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team moves a lender's service from Elastic Beanstalk, where AWS runs the app for you,
to EKS, AWS's Kubernetes. Some settings have nowhere to go. This app runs the service both
ways, sends both the same requests, and names what broke.

**Live demo: [beanstalk-eks-move-check.demo.tanglement.ai](https://beanstalk-eks-move-check.demo.tanglement.ai)**

All lenders, settings and loans are made up.

![Three things that would break, each with a fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/beanstalk-eks-move-check/docs/screenshot.png)

## Try it

1. Open the page. **Loan document upload** already reads **Not ready: 3 things would break**, such as a refused 12 MB closing document.
2. Press **Fix: Allow the same upload size**. Both copies run again. Two things are left, and a **Fixed** line names the setting.
3. Under **Edit one Beanstalk setting**, pick **Point the health check at a page that redirects** and press **Check again**. A third line says the new copy passes a health check the old one fails.
4. Under **Made-up service**, choose **Payoff quote API** and press **Check again**. A quote asked in the Chicago evening is now dated tomorrow.
5. Press **Start over** to return to the first visit.

## What it does

| Part | Holds |
|---|---|
| Verdict | One line for each thing that would break, with its fix |
| The same requests | What each copy answered in this run |
| Every setting | Carried, changed, no counterpart or a person decides, with old and new lines |
| Files to commit | Kubernetes manifests, a Terraform module and `azure-pipelines.yml` |
| Command line | The same check with an exit code: 0 ready, 1 would break, 2 not checked |

## Why it is built this way

- **Broken means two answers differ.** One C# program runs twice behind nginx. One copy is set up from the Beanstalk files. The other is set up only from the generated manifests, so a wrong file changes its answer.
- **Nothing is dropped silently.** Every `option_settings` entry, `.ebextensions` key and proxy directive gets a row. An unknown one reads "a person decides".
- **No secret is written.** A secret becomes a Secrets Manager reference. The pod's role may read only that secret.
- **Files are checked by their own tools.** kubeconform checks the manifests in each run. `terraform validate` checks each distinct module when the image is built.
- **A saved configuration outranks `.ebextensions`.** The table shows both lines when a setting is given twice.

![Both copies answering the same requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/beanstalk-eks-move-check/docs/detail.png)

## Who runs it this way

- [Configuration files](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/ebextensions.html): settings, resources and instance commands.
- [Environment properties](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/environments-cfg-softwaresettings.html): also shows a property filled from a resource with `Ref`.
- [Precedence](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/command-options.html): a saved configuration wins over a configuration file.
- [Attached databases](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/using-features.managing.db.html): Beanstalk sets the `RDS_` variables itself.
- [Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): any status from 200 to 399 passes.
- [Ingress annotations](https://docs.f5.com/nginx-ingress-controller/configuration/ingress-resources/advanced-configuration-with-annotations/): the upload limit is 1 MB unless set.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Read Beanstalk files]
  P --> T[Translate]
  T --> F[Manifests, Terraform, pipeline]
  P --> L[nginx and C# service, Beanstalk copy]
  F --> R[nginx and C# service, EKS copy]
  L --> C[Compare answers]
  R --> C
  F --> K[kubeconform]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| Service under test | C#, ASP.NET Core on .NET 10 |
| Check and API | Python 3.11, FastAPI, Uvicorn, PyYAML |
| Proxy | nginx |
| Checks on files | kubeconform, Terraform |
| Tests and container | pytest, ruff, Docker |

## Run it

Needs Docker.

```bash
cd projects/beanstalk-eks-move-check
docker build --target test -t movecheck-test .
docker build -t movecheck .
docker run --rm movecheck python -m movecheck check loan-docs
docker run --rm -p 8080:8080 movecheck
```

The third line prints three problems and exits with 1. Then open http://localhost:8080.

## Technical details

- **Run for real:** the service, nginx, the upload limit and the added page header. The health check is one request, judged as each side judges it.
- **Played:** a schedule is its request sent once. A time zone is a variable. Setup commands are never executed.
- **Stand-ins:** document store, scan queue, alert topic, database, secret store. No AWS account or cluster is used.
- **Only read:** instance size, scaling, rollout, network, certificate, logs and patching. The pipeline file has not been run.
- **Privacy:** no upload, free text, sign-in or stored visitor data.
- **Limits:** one check runs at a time. After 40 seconds waiting, a visitor is told it is busy.
- **Tests:** broken and fixed cases, secrets, precedence, broken YAML, redirects and `__` names.
- **Assumes:** the F5 NGINX Ingress Controller with snippets enabled, the Secrets Store CSI driver with secret sync, its AWS provider, EKS Pod Identity, and the AWS Toolkit for Azure DevOps with a service connection.
- **Left out:** your own files, cost and timeline. Fixed services keep results checkable.
- **Main choice:** local reproduction, not a real cluster, which would need an account.
- **At ten times the size:** queue checks and run them on workers, and read real environments through the AWS API.
- **Data and law:** no people's data is held. Real mortgage files would bring duties such as the Safeguards Rule, which covers [financial institutions](https://www.law.cornell.edu/cfr/text/16/314.2) and requires [encryption of customer information](https://www.law.cornell.edu/cfr/text/16/314.4).

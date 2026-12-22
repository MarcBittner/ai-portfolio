# gitops-question-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gitops-question-lab-demo.tanglement.dev

![a developer question, what the cluster does with it, and the YAML to edit](docs/screenshot.png)

People who help developers with Argo CD answer the same questions again and again, and a written answer is easy to get subtly wrong. This lab turns each question into an example you can run: change the YAML until it works, then publish the reply and a tutorial from that run. It also collects what confused people for the product team. The questions, people and notes are invented, and the cluster is simulated.

## Try it

1. Open the page. It shows **Every release scales us back to 2 pods**, already run. The last red line says the release undid the autoscaler.
2. At the end of **Application (edit me)**, add the block below, indented two spaces under `spec`, and press **Run sync**. The status reads **Synced**, yet the goal still says **Not fixed yet** and the cluster is at 2 replicas.

   ```yaml
     ignoreDifferences:
       - group: apps
         kind: Deployment
         jsonPointers:
           - /spec/replicas
   ```

3. Press **Show a fix**. One sync option is added, the cluster keeps 5 replicas and the goal reads **Fixed**.
4. Press **Write the tutorial**. You get a page with the question, what goes wrong, why, and the YAML that just passed. **Draft the reply** gives the short forum answer.
5. Type a sentence under **What confused the developer here?**, press **Add note**, then **Build feedback report**. Topics are listed with the most reported first.

## Why it is built this way

- A tutorial or reply unlocks only after the YAML passes, so nothing unrun gets published. Editing the YAML locks it again.
- The check is what the developer wants to happen, not a green **Synced** label. Step 2 shows why those differ.
- The Application is read strictly. A misspelled key such as `selfheal` is reported instead of silently ignored.
- The server keeps nothing between requests. One visitor's YAML and notes are never shown to another.

## Technical details

- Go 1.22, `net/http`, `gopkg.in/yaml.v3`. One static page in plain JavaScript, served by the same binary.
- `internal/lab` holds the simulation: sync order (PreSync hooks, sync waves, kind), pruning, self-heal, `ignoreDifferences` with JSON pointers, and `CreateNamespace`.
- Tests check that every question fails as asked and passes with its fix, that `ignoreDifferences` alone does not keep the replica count, and that bad YAML is an error. CI runs them with the race detector.
- Not included: a real Kubernetes API or Argo CD server. The simulation covers only the behaviour these five questions need. `jqPathExpressions`, Helm and Kustomize are not supported.

```sh
docker build -t gitops-question-lab . && docker run -p 8080:8080 gitops-question-lab
```

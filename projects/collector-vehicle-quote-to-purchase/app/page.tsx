import Workbench from "./workbench";

export default function Page() {
  return (
    <>
      <header className="top">
        <h1>Collector-vehicle insurance: quote, application and purchase</h1>
        <p>
          A customer-facing sales flow in the words of a Digital Sales team: quote a collector car, verify identity with
          OAuth2/OIDC, submit the application and bind a policy, served over REST and GraphQL APIs. The other two tabs
          hold the manager&apos;s side of the same service: a release-readiness gate for code quality, operational
          readiness, observability, security and container rollout, and a team-health and quarterly capacity plan.
          Synthetic vehicles, people and policies.
        </p>
      </header>
      <Workbench />
    </>
  );
}

import { plural } from "./draft";
import type { Result } from "./types";

export function WayBack({ result: { way_back: b, current_version } }: { result: Result }) {
  if (b.checked === 0) {
    return (
      <section className="panel">
        <h2>The way back</h2>
        <p>Worked out once at least one workspace can take the release safely.</p>
      </section>
    );
  }
  return (
    <section className="panel back">
      <h2>The way back</h2>
      {b.destroys === 0
        ? <p>After the release, pinning {current_version} again destroys nothing in the {plural(b.checked, "safe workspace")}.</p>
        : (
          <>
            <p>
              <b>Pinning {current_version} again after the apply would destroy {plural(b.destroys, "object")}</b> in{" "}
              {plural(b.workspaces.length, "workspace")}. The old version does not know the new names.
            </p>
            {b.module && (
              <p>
                Publish {b.version} next to the release: {current_version} plus the blocks below. Going back to it
                destroys {b.after}.
              </p>
            )}
            {b.module && (
              <details><summary>Show moved.tf for {b.version}</summary><pre>{b.module}</pre></details>
            )}
            {Object.keys(b.own).length > 0 && (
              <details>
                <summary>{plural(Object.keys(b.own).length, "workspace")} must also reverse their own blocks</summary>
                {Object.entries(b.own).map(([name, text]) => <div key={name}><h4>{name}</h4><pre>{text}</pre></div>)}
              </details>
            )}
          </>
        )}
    </section>
  );
}

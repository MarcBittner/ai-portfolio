import { Table } from '@trussworks/react-uswds';
import { link } from './route';
import type { Plan } from './text';
import { at, plural } from './text';

export function Packages({ plan }: { plan: Plan }) {
  return (
    <>
      <h1 tabIndex={-1}>Clearance packages</h1>
      <p className="lead">A package is a frozen copy of the plan. Later changes show beside it. They do not change it.</p>
      {plan.packages.length === 0 && <p>No package yet. <a href={link(plan.id)}>Go to the sign-offs</a>: all 6 have to hold before you can send one.</p>}
      {plan.packages.map((k) => {
        const moved = k.answers.filter((a) => a.nowInPlan !== null).length;
        return (
          <section key={k.id} aria-labelledby={`package-${k.number}`}>
            <h2 id={`package-${k.number}`}>Package {k.number}</h2>
            <p>Sent {at(k.sentAt)} by the {k.sentBy}. {moved ? `${plural(moved, 'answer')} changed in the plan since.` : 'The plan still has the same answers.'}</p>
            <p>Signed by: {k.signOffs.map((s) => `${s.by} (${at(s.at)})`).join(', ')}.</p>
            <Table bordered fullWidth stackedStyle="default" caption={`Answers in package ${k.number}`}>
              <thead><tr><th scope="col">Section</th><th scope="col">Question</th><th scope="col">In the package</th><th scope="col">In the plan now</th></tr></thead>
              <tbody>
                {k.answers.map((a) => (
                  <tr key={a.label}>
                    <td data-label="Section">{a.section}</td>
                    <th scope="row" data-label="Question">{a.label}</th>
                    <td data-label="In the package">{a.value}</td>
                    <td data-label="In the plan now" className={a.nowInPlan !== null ? 'hit' : ''}>{a.nowInPlan ?? 'Same'}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </section>
        );
      })}
    </>
  );
}

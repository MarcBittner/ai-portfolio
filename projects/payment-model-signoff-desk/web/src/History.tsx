import { Table } from '@trussworks/react-uswds';
import type { Plan } from './text';
import { at } from './text';

export const History = ({ plan }: { plan: Plan }) => (
  <>
    <h1 tabIndex={-1}>History</h1>
    <p className="lead">Each saved answer, sign-off and package of {plan.name}, newest first, with the sign-offs a change withdrew.</p>
    {plan.events.length === 0 ? <p>Nothing has been saved in this plan yet.</p> : (
      <Table bordered fullWidth stackedStyle="default" caption="Changes to the plan">
        <thead><tr><th scope="col">Revision</th><th scope="col">When and who</th><th scope="col">What</th><th scope="col">Sign-offs withdrawn</th></tr></thead>
        <tbody>
          {plan.events.map((e) => (
            <tr key={e.id}>
              <th scope="row" data-label="Revision">{e.revision}</th>
              <td data-label="When and who">{at(e.at)}, {e.by}</td>
              <td data-label="What">
                {e.kind === 'ANSWER' && <>{e.subject}: {e.was} to <strong>{e.now}</strong></>}
                {e.kind === 'SIGN_OFF' && <>{e.subject} signed off</>}
                {e.kind === 'PACKAGE' && <>{e.subject} sent to clearance</>}
              </td>
              <td data-label="Sign-offs withdrawn" className={e.withdrew.length ? '' : 'quiet'}>{e.withdrew.join(', ') || 'None'}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    )}
  </>
);

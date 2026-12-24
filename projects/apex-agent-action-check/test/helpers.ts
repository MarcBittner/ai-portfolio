import { readFileSync } from 'node:fs';
import { parseOrg } from '../core/org';
import { check, type CheckInput } from '../core/check';

const read = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
export const cls = (name: string) => read(`force-app/main/default/classes/${name}.cls`);
export const permissions = read('force-app/main/default/permissionsets/Invoice_Agent.permissionset-meta.xml');
export const orgText = read('org/sample-org.json');
export const org = (perm = permissions, text = orgText) => parseOrg(text, perm);

export const input = (source: string, over: Partial<CheckInput> = {}): CheckInput =>
  ({ source, apiVersion: 66, bindings: {}, kinds: {}, verifiedOnly: false, org: org(), ...over });
export const run = (source: string, over: Partial<CheckInput> = {}) => check(input(source, over));
export const probe = (r: ReturnType<typeof check>, id: string) => {
  const p = r.probes.find((x) => x.id === id);
  if (!p) throw new Error(`no probe ${id}: ${r.problem?.message}`);
  return p;
};

/** An action with one text input `n` and one text output `out`; the body fills `r.out` for request `q`. */
export const action = (body: string, { sharing = 'with sharing', extra = '', inputs = '' } = {}) => `
public ${sharing} class Probe {
  public class Req {
    @InvocableVariable(label='Invoice number') public String n;
    ${inputs}
  }
  public class Res { @InvocableVariable(label='Out') public String out; }
  @InvocableMethod(label='Probe')
  public static List<Res> go(List<Req> reqs) {
    List<Res> all = new List<Res>();
    for (Req q : reqs) { Res r = new Res(); ${body} all.add(r); }
    return all;
  }
  ${extra}
}`;

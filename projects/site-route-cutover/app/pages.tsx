import { cookies } from 'next/headers';
import Link from 'next/link';
import { RouteId, pageMeta, route, sideFor, state } from '@/lib/migration';
import { NEW_COOKIE, OLD_COOKIE, read, Side } from '@/lib/session';

export type Search = Promise<{ side?: string; msg?: string }>;

export async function visit(id: RouteId, search: Search) {
  const { side: asked, msg } = await search;
  const jar = await cookies();
  const r = route(state(), id);
  const side: Side = r.retired ? 'new' : asked === 'old' || asked === 'new' ? asked : sideFor(r, jar.get('vid')?.value ?? '');
  const email = read(side, { [OLD_COOKIE]: jar.get(OLD_COOKIE)?.value, [NEW_COOKIE]: jar.get(NEW_COOKIE)?.value });
  return { side, msg, member: email ? state().members[email] : undefined, preview: asked === side };
}

export const metadataFor = async (id: RouteId, search: Search) => {
  const { side } = await visit(id, search);
  return { title: pageMeta[side][id].title, alternates: { canonical: pageMeta[side][id].canonical } };
};

export function Frame({ side, msg, preview, children }: { side: Side; msg?: string; preview: boolean; children: React.ReactNode }) {
  return (
    <main className={side}>
      <p className="served">
        <strong>{side === 'new' ? 'New Next.js page' : 'Old site page'}</strong> {preview ? '(opened as a preview)' : '(chosen by the traffic split)'}
      </p>
      <nav>
        <Link href="/">Migration board</Link>
        <a href={`/plans?side=${side}`}>Plans</a>
        <a href={`/signin?side=${side}`}>Sign in</a>
        <a href="/account?side=old">Open old account page</a>
        <a href="/account?side=new">Open new account page</a>
      </nav>
      {msg && <p className="msg" role="status">{msg}</p>}
      {children}
    </main>
  );
}

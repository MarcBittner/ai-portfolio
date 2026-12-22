import type { Page } from "@/lib/view";

export function Preview({ page }: { page: Page }) {
  if (page.status !== 200)
    return (
      <div className="site error">
        <strong>{page.status}</strong>
        <p>{page.error}</p>
      </div>
    );
  return (
    <div className="site">
      <div className="brand">Tidewell Coffee</div>
      {page.sections.map((s, i) => {
        if (s.kind === "hero")
          return (
            <section key={i} className="hero">
              <h3>{s.headline}</h3>
              <p>{s.sub}</p>
            </section>
          );
        if (s.kind === "quote")
          return (
            <blockquote key={i}>
              “{s.quote}” <cite>{s.by}</cite>
            </blockquote>
          );
        if (s.kind === "posts")
          return (
            <section key={i}>
              <h4>{s.title}</h4>
              <div className="cards">
                {s.posts.map((p) =>
                  p.title === null ? (
                    <article key={p.id} className="broken">
                      {p.id}
                    </article>
                  ) : (
                    <article key={p.id}>
                      <b>{p.title}</b>
                      <p>{p.excerpt}</p>
                      <small>by {p.author}</small>
                    </article>
                  ),
                )}
              </div>
            </section>
          );
        return (
          <div key={i} className="skipped">
            Desk note: the CMS sent a “{s.component}” block and the front end has no component for it. Visitors see nothing here.
          </div>
        );
      })}
    </div>
  );
}

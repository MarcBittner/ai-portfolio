import Workbench from "./workbench";

export default function Page() {
  return (
    <>
      <header className="top">
        <h1>Intent search over a synthetic private-company universe</h1>
        <p>
          Type what a fund analyst would ask, such as &quot;cybersecurity companies that have raised a series A&quot;, and get
          ranked companies where every fact carries its source and date, or an honest &quot;not found&quot;. Built for the
          problem Capix works on: sourcing private companies from websites, investor reports and job postings. All 40
          companies, 8 reports and 60 job postings below are synthetic.
        </p>
      </header>
      <section className="disclose" aria-label="Where AI is used">
        <b>Where AI is used.</b> Nowhere on the guided path: the sentence is parsed by a <b>Rules engine (no model)</b>. An
        optional button asks a model to propose criteria; tested code then keeps only criteria it can verify against the
        sources. Ranking, sources, confidence, the review queue, fund isolation and the audit chain are all code.
      </section>
      <Workbench />
      <footer className="foot">
        Independent portfolio demo built for Capix; not affiliated with Capix and not their product. Every company, report,
        job posting and CSV row on this page is synthetic.
      </footer>
    </>
  );
}

import Workbench from "./workbench";

export default function Page() {
  return (
    <>
      <header className="top">
        <h1>Bulk records ingest and de-identification desk</h1>
        <p>
          A company hands over years of raw records. This desk takes them in chunk by chunk, removes personal
          information before anything is stored, keeps the data in a typed model that stays fast, and lets a lab read
          only what has passed the gate. A crashed run resumes where it stopped, with the same result. All records are
          synthetic. TypeScript and Next.js end to end.
        </p>
      </header>
      <Workbench />
    </>
  );
}

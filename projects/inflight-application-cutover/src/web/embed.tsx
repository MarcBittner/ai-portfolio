import "./setup";
import { StrictMode, useEffect, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import useSWR from "swr";
import { applyAnswers } from "../shared/answers";
import { carry } from "../shared/carry";
import type { NewApplication, OldApplication } from "../shared/model";
import { partnerOf } from "../shared/partners";
import { api, ApiError, messageOf, type CustomerReply, type EmbedMessage } from "./api";
import { NewForm, type Save } from "./NewForm";
import { OldForm } from "./OldForm";
import { Notice } from "./parts";
import "./style.css";

const query = new URLSearchParams(location.search);
const id = query.get("application") ?? "";
const preview = query.get("preview") === "1";
const path = `/api/customer/${encodeURIComponent(id)}`;

const tell = (message: EmbedMessage) => {
  if (window.parent !== window) window.parent.postMessage(message, location.origin);
};

function Preview({ old }: { old: OldApplication }) {
  const partner = partnerOf(old.partner)!;
  const [app, setApp] = useState<NewApplication>(() => carry(old, partner).app);
  const save: Save = async (answers, submit) => {
    const result = applyAnswers(app, answers, partner);
    if ("error" in result) throw new Error(result.error);
    setApp(submit ? { ...result.app, status: "SUBMITTED" } : result.app);
  };
  return (
    <>
      <Notice tone="info">Preview. It works like the real form, but nothing is saved.</Notice>
      <NewForm app={app} partner={partner} save={save} />
    </>
  );
}

function Embed() {
  const { data, error, mutate } = useSWR<CustomerReply, Error>(path, (url: string) => api<CustomerReply>(url));
  const [conflict, setConflict] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const observer = new ResizeObserver(() => tell({ source: "application-form", type: "height", height: Math.ceil(root.current!.getBoundingClientRect().height) }));
    observer.observe(root.current!);
    return () => observer.disconnect();
  }, []);

  const send = async (part: "old" | "new", body: object) => {
    setConflict(false);
    try {
      const reply = await api<CustomerReply>(`${path}/${part}`, { revision: data!.app.revision, ...body });
      await mutate(reply, { revalidate: false });
      tell({ source: "application-form", type: "saved" });
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 409) {
        setConflict(true);
        await mutate();
      }
      throw problem;
    }
  };

  const partner = data && partnerOf(data.partner);
  let form: ReactNode = null;
  if (data && partner) {
    if (data.form === "paused")
      form = (
        <Notice tone="warn">
          <strong>Your answers are safe.</strong> We are moving your application to a new form. Saving is paused until that is done.
        </Notice>
      );
    else if (data.form === "new") form = <NewForm app={data.app} partner={partner} save={(answers, submit = false) => send("new", { answers, submit })} />;
    else if (!preview) form = <OldForm key={data.app.revision} app={data.app} act={(action) => send("old", action)} />;
    else if (data.app.entity_type === "TRUST") form = <Notice tone="warn">The new form has no trusts yet, so there is nothing to show.</Notice>;
    else form = <Preview old={data.app} />;
  }
  return (
    <div ref={root} data-partner={partner?.id} className="bg-page">
      {partner && (
        <header className="bg-brand px-5 py-3.5 text-white">
          <h1 className="text-lg font-semibold">{partner.name}</h1>
          <p className="text-sm">{partner.product}</p>
        </header>
      )}
      <main className="mx-auto grid max-w-xl gap-5 bg-white p-5">
        {error && !data && <Notice tone="bad">{messageOf(error)}</Notice>}
        {!data && !error && <p className="text-sm text-quiet">Opening your application…</p>}
        {conflict && <Notice tone="warn">This application changed somewhere else in the meantime. You now see the latest version.</Notice>}
        {form}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Embed />
  </StrictMode>,
);

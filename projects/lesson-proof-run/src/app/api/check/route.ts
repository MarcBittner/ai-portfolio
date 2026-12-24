import { proveLesson } from "@/proof/prove.ts";
import { BadLesson, readLessonText } from "@/proof/text.ts";
import { Problem, jsonBody, route } from "@/server/http.ts";

/** Proves one pasted lesson. Nothing is stored and nothing is logged. */
export const POST = route(async (req: Request) => {
  const { text } = await jsonBody(req);
  if (typeof text !== "string") throw new Problem(422, "Send the lesson as text.");
  try {
    const t = performance.now();
    const lesson = readLessonText(text);
    const report = proveLesson(lesson);
    return { report, grade: lesson.grade, ms: performance.now() - t };
  } catch (e) {
    if (e instanceof BadLesson) throw new Problem(422, e.message);
    throw e;
  }
});

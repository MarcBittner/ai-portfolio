import { nextStep, QUESTIONS } from "./intake";

check("A thyroid history sends the patient to a clinician before checkout", () => {
  same(QUESTIONS.some((q) => q.id === "thyroidHistory"), true, "the question is asked");
  same(nextStep({ currentMedication: "none", thyroidHistory: "yes" }), "clinician", "next step");
  same(nextStep({ currentMedication: "none", thyroidHistory: "no" }), "checkout", "next step");
});

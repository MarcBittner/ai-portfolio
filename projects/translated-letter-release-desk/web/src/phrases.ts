import { fill, linesOf, maskLetter, sentencesOf } from "./letter";

/** Sample sentences stored for the demo, not reviewed by a certified translator. {} stands for a fact, in the order of the English sentence. */
const PHRASES: { english: string; Spanish: string; Vietnamese: string; Chinese: string }[] = [
  { english: "Your interview for food benefits is on {} at {}.",
    Spanish: "Su entrevista para los beneficios de alimentos es el {} a las {}.",
    Vietnamese: "Buổi phỏng vấn xin trợ cấp thực phẩm của quý vị là {} lúc {}.",
    Chinese: "您的食品福利面谈时间是{}{}。" },
  { english: "Please bring proof of income and proof of address.",
    Spanish: "Traiga un comprobante de ingresos y un comprobante de domicilio.",
    Vietnamese: "Vui lòng mang theo giấy tờ chứng minh thu nhập và địa chỉ.",
    Chinese: "请携带收入证明和住址证明。" },
  { english: "If you cannot come, call {} before {}.",
    Spanish: "Si no puede venir, llame al {} antes del {}.",
    Vietnamese: "Nếu quý vị không thể đến, hãy gọi {} trước {}.",
    Chinese: "如果您不能来，请在{2}之前致电{1}。" },
  { english: "If you miss the interview, we may deny your application.",
    Spanish: "Si falta a la entrevista, podríamos negar su solicitud.",
    Vietnamese: "Nếu quý vị bỏ lỡ buổi phỏng vấn, chúng tôi có thể từ chối đơn của quý vị.",
    Chinese: "如果您错过面谈，我们可能会拒绝您的申请。" },
  { english: "Your food benefits will stop on {} because we did not receive your renewal form.",
    Spanish: "Sus beneficios de alimentos terminarán el {} porque no recibimos su formulario de renovación.",
    Vietnamese: "Trợ cấp thực phẩm của quý vị sẽ ngừng vào {} vì chúng tôi không nhận được mẫu đơn gia hạn của quý vị.",
    Chinese: "您的食品福利将于{}停止，因为我们没有收到您的续期表格。" },
  { english: "You have the right to a fair hearing.",
    Spanish: "Usted tiene derecho a una audiencia imparcial.",
    Vietnamese: "Quý vị có quyền yêu cầu một phiên điều trần công bằng.",
    Chinese: "您有权要求公平听证。" },
  { english: "You must ask for a hearing by {}.",
    Spanish: "Debe pedir la audiencia a más tardar el {}.",
    Vietnamese: "Quý vị phải yêu cầu phiên điều trần chậm nhất là {}.",
    Chinese: "您必须在{}或之前提出听证要求。" },
  { english: "If you ask before {}, your benefits of {} a month will continue until the decision.",
    Spanish: "Si la pide antes del {}, sus beneficios de {} al mes continuarán hasta la decisión.",
    Vietnamese: "Nếu quý vị yêu cầu trước {}, trợ cấp {} mỗi tháng của quý vị sẽ tiếp tục cho đến khi có quyết định.",
    Chinese: "如果您在{}之前提出要求，您每月{}的福利将持续到作出决定为止。" },
  { english: "Case number: {}", Spanish: "Número de caso: {}", Vietnamese: "Số hồ sơ: {}", Chinese: "案件编号：{}" },
];

const key = (s: string) => s.replace(/\{f?\d*\}/g, "{}").replace(/[.\s]+$/, "").toLowerCase();
const known = new Map(PHRASES.map((p) => [key(p.english), p]));

/** The draft without a model: stored sentences only. An unknown sentence stays in English, and the check blocks it. */
export function phraseDraft(english: string, language: string): { text: string; untranslated: number } {
  const { text, facts } = maskLetter(english);
  let untranslated = 0;
  const lines = linesOf(text).map((line) => sentencesOf(line).map((sentence) => {
    const form = (known.get(key(sentence)) as Record<string, string> | undefined)?.[language];
    if (!form) { untranslated++; return sentence; }
    const marks = sentence.match(/\{f\d+\}/g) ?? [];
    let next = 0;
    return form.replace(/\{(\d?)\}/g, (_, n) => marks[n ? +n - 1 : next++]);
  }).join(language === "Chinese" ? "" : " "));
  return { text: fill(lines.join("\n"), facts, language), untranslated };
}

import { createContext, useContext } from "react";
import type { Both, Lang } from "./types";

const W = {
  title: ["May this bulk order go out?", "这张大货单能下吗？"],
  lede: ["For sourcing teams: compares what the client approved, what the factory last wrote in chat and what the ERP holds. All data is invented.",
    "给采购团队用：核对客户批准的、工厂在聊天里最后说的和ERP里存的。所有数据都是虚构的。"],
  n_send: ["Next: send the factory the message below, then add its reply.", "下一步：把下面的消息发给工厂，再录入回复。"],
  n_send_c: ["Next: send the client the message below, then add the reply.", "下一步：把下面的消息发给客户，再录入回复。"],
  n_decide: ["Next: accept the new figure, raise your limit, or ask the factory for a better one.", "下一步：接受新数字、提高上限，或请工厂再报。"],
  n_read: ["Next: read the message the rules did not fully understand.", "下一步：看一下规则没有完全看懂的消息。"],
  n_release: ["Next: update the ERP and release the order.", "下一步：更新ERP并放行。"],
  n_finish: ["Next: the ERP did not answer. Check whether the update was saved.", "下一步：ERP没有回应，核对是否已存。"],
  n_sheet: ["The order sheet is ready to send to the factory.", "生产单可以发给工厂了。"],
  go_evidence: ["Go to the decision", "去决定"], go_draft: ["Go to the message", "去看消息"], go_release: ["Go to the release", "去放行"], go_sheet: ["Go to the order sheet", "去看生产单"],
  worth: ["order value", "订单金额"], undo: ["Undo last step", "撤销上一步"], bad_number: ["Not a usable number. The last good one still counts.", "数字不可用，仍按上一个有效数字。"],
  bad_form: ["Order quantity must be a whole number from 1 to 10,000,000. The price limit must be above zero, the lead time limit a whole number from 1 to 1,000. Both limits may stay empty.", "订单数量须为1至10,000,000的整数。单价上限须大于零，交期上限须为1至1,000的整数，两项都可留空。"],
  unknown: ["words the rules do not know", "规则不认识的话"], misread: ["The model misread it", "模型读错"],
  reset: ["Reset sample data", "恢复示例数据"],
  own: ["Check your own item", "核对自己的款"],
  hold: ["Do not start bulk", "大货先别开始"],
  save: ["Agreed. Update the ERP and release", "已谈妥，可更新ERP并放行"],
  ready: ["Everything matches. Ready to release", "全部一致，可以放行"],
  released: ["Released to bulk", "已放行大货"],
  stop: ["Stop the factory: something changed after release", "通知工厂停：放行后又有变动"],
  open1: ["1 open point", "1处未定"], openN: ["{n} open points", "{n}处未定"],
  tab_hold: ["Hold", "暂停"], tab_save: ["Agreed", "已谈妥"], tab_ready: ["Ready", "可放行"], tab_released: ["Released", "已放行"], tab_stop: ["Stop", "停"],
  qty: ["Order quantity", "订单数量"], max_price: ["Price limit (¥)", "单价上限（元）"], max_lead: ["Lead time limit (days)", "交期上限（天）"],
  field: ["Spec", "项目"], approved: ["Client approved", "客户批准"], factory: ["Factory's last word", "工厂最后答复"], erp: ["ERP record", "ERP记录"],
  result: ["Result", "结果"], limit_col: ["not the client's to decide", "不由客户决定"], none: ["nothing", "无"],
  s_agreed: ["Agreed", "一致"], s_changed: ["Changed after approval", "批准后又改"], s_refused: ["Refused", "做不到"], s_unconfirmed: ["Not a firm yes", "没有明确答复"],
  s_question: ["Waiting for an answer", "等答复"], s_unclear: ["Unclear", "写得不清"], s_missing: ["Never written down", "没有写明"], s_waiting: ["Factory has not answered", "工厂未答复"],
  s_over: ["Over your limit", "超出上限"], s_check: ["Check the model's reading", "请核对模型读数"], accepted: ["accepted by the buyer", "采购已接受"],
  evidence: ["What was said about", "消息依据："],
  other_quotes: ["Other messages about this", "其他相关消息"],
  st_firm: ["firm", "明确"], st_hedged: ["maybe", "含糊"], st_refused: ["refused", "拒绝"], st_question: ["question", "提问"], st_conditional: ["with a condition", "有条件"], st_unclear: ["unclear", "不清"],
  by_rules: ["read by rules", "规则读取"], by_model: ["read by the language model", "语言模型读取"],
  counts_a: ["This is the approved value", "以此为批准值"], counts_f: ["This is the factory's last word", "以此为工厂最后答复"],
  wrong: ["Wrong reading", "读错了"], why_wrong: ["Why is it wrong?", "为什么读错？"], set_aside: ["Set it aside", "排除"], cancel: ["Cancel", "取消"],
  route: ["Who should give way?", "由谁让步？"], hold_f: ["Hold the factory to {v}", "要求工厂按{v}做"], ask_c: ["Ask the client to accept {v}", "请客户接受{v}"],
  accept: ["Accept {v}", "接受{v}"], check_yes: ["Yes, that is right", "对，没读错"], check_no: ["No, wrong reading", "不对，读错了"],
  to_read: ["Not fully understood by the rules", "规则没有完全看懂"], about: ["about", "关于"], read_it: ["I have read it, nothing changes", "已看过，不影响"],
  msg_factory: ["Message to the factory", "发给工厂的消息"], msg_client: ["Message to the client", "发给客户的消息"],
  copy: ["Copy", "复制"], copied: ["Copied", "已复制"], copy_failed: ["The browser refused. Select the text and copy it.", "浏览器不允许，请手动选中复制。"],
  template: ["Standard wording, no language model", "标准措辞，未用语言模型"], word_it: ["Let the model word it", "让模型改写"],
  worded: ["Worded by {m}. Values, units and the hold line were checked.", "由{m}改写，数值、单位和暂停要求已核对。"], word_refused: ["Standard wording. The model's draft was not used: {w}.", "标准措辞。模型的稿子没有采用：{w}。"],
  no_model: ["No language model is connected. Rules read the messages.", "未接语言模型，由规则读取消息。"],
  model_on: ["Rules read the messages. A language model adds readings, which a person must confirm.", "由规则读取消息。语言模型可补充读数，须由人确认。"],
  reply: ["Add the reply", "录入回复"], from: ["From", "来自"], client: ["Client", "客户"], fac: ["Factory", "工厂"], us: ["Us", "我方"],
  reply_ph: ["Paste the reply, Chinese or English", "粘贴回复，中英文都可以"], add: ["Read this reply", "读取回复"], sample_f: ["Add sample factory reply", "加入示例：工厂回复"], sample_c: ["Add sample client reply", "加入示例：客户回复"],
  talk: ["Conversation", "对话"], no_tr: ["No translation: no language model is connected.", "没有译文：未接语言模型。"], tr_model: ["Translated by {m}, numbers checked", "由{m}翻译，数字已核对"],
  tr_refused: ["The model's translation changed a number and was thrown away.", "模型译文数字有误，已弃用。"], tr_failed: ["No translation: the language model did not answer.", "没有译文：语言模型没有回应。"], reading: ["The model is reading…", "模型读取中…"],
  model_all: ["Let the model read them too", "让模型也读一遍"],
  changes: ["ERP update", "ERP更新"], code: ["ERP field", "ERP字段"], now: ["Now", "现在"], becomes: ["Becomes", "改为"], because: ["Because", "依据"],
  no_changes: ["The ERP already holds the agreed values.", "ERP已是谈妥的数值。"], later: ["Agreed values the ERP does not hold yet. They are saved in one go when nothing is open.", "已谈妥但ERP还没有的数值。全部谈妥后一次写入。"],
  go: ["Update ERP and release", "更新ERP并放行"], again: ["Update ERP and release a new revision", "更新ERP并放行新版"], finish: ["Check and finish", "核对并完成"], load: ["Load the current record", "载入最新记录"],
  fault: ["Test a failure", "模拟故障"], f_none: ["ERP answers normally", "ERP正常"], f_lost: ["ERP saves, but its answer is lost", "ERP已存，但回应丢失"], f_colleague: ["A colleague edits the record first", "同事先改了记录"],
  e424: ["The ERP did not answer. The update may or may not be saved. Press “Check and finish”: it sends the same request, which the ERP will not write twice.", "ERP没有回应，可能存了也可能没存。请按“核对并完成”：会发送同一个请求，ERP不会写两次。"],
  e409: ["The ERP record is no longer the version this page holds: a colleague, or an earlier request of yours, changed it. Nothing was written now. Load the current record and compare again.", "ERP记录已不是本页的版本：可能是同事改过，也可能是您之前的请求已存入。这次没有写入任何内容。请载入最新记录再核对。"],
  log: ["ERP log", "ERP日志"], version: ["version", "版本"],
  sheet_old: ["This sheet is out of date.", "此生产单已过期。"], revision: ["revision", "修订"],
  own_help: ["Paste one item's conversation. Start each message with who is speaking, for example “Factory: ” or “客户：”. Copied chat with name, date and time also works.", "粘贴一个款的对话。每条消息以说话人开头，例如“工厂：”或“Client: ”。带姓名、日期、时间的聊天记录也可以。"],
  sku: ["Item number", "款号"], name: ["Item name", "品名"], unit: ["Sold by", "计价单位"], piece: ["piece", "件"], pair: ["pair", "对"], required: ["Must be agreed before release", "放行前必须谈妥"],
  conv: ["Conversation", "对话"], record: ["ERP record, one “code, value” per line (may stay empty)", "ERP记录，每行“字段, 值”（可留空）"], example: ["Fill in an example", "填入例子"], next: ["Read the conversation", "读取对话"],
  who: ["Who is who?", "谁是谁？"], pick: ["choose", "请选择"], check: ["Check this item", "核对此款"], too_many: ["You have 12 items. Reset the sample data to start again.", "已有12款。请先恢复示例数据。"], same_sku: ["That item number is already open.", "这个款号已经打开。"],
  loading: ["Loading…", "载入中…"], refused_readings: ["Readings by the model that failed a check", "未通过核对的模型读数"], retry: ["Try again", "重试"],
} as const;

export type Key = keyof typeof W;
export const words = W as Record<Key, readonly [string, string]>;

export function say(lang: Lang, key: Key, fill: Record<string, string | number> = {}): string {
  return Object.entries(fill).reduce((s, [k, v]) => s.replace(`{${k}}`, String(v)), words[key][lang === "en" ? 0 : 1]);
}

export const LangContext = createContext<Lang>("en");
export function useWords() {
  const lang = useContext(LangContext);
  const other: Lang = lang === "en" ? "zh" : "en";
  return {
    lang, other,
    w: (key: Key, fill?: Record<string, string | number>) => say(lang, key, fill),
    b: (x: Both | null | undefined) => x?.[lang] ?? "",
  };
}

// Attaches the assistant to any reply box the agent clicks into.
const DEFAULT_API = "https://support-reply-writing-assistant.demo.tanglement.ai";
chrome.storage.sync.get({ api: DEFAULT_API }, ({ api }) => {
  const hook = el => { if (el && el.tagName === "TEXTAREA") ReplyAssist.attach(el, { api, surface: "extension", button: true }); };
  document.addEventListener("focusin", e => hook(e.target));
  hook(document.activeElement);
});

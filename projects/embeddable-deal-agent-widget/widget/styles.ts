export const CSS = `
:host { all: initial; }
* { box-sizing: border-box; font: 14px/1.45 system-ui, sans-serif; }
.launcher { position: fixed; right: 20px; bottom: 20px; background: #1d4ed8; color: #fff; border: 0; border-radius: 24px; padding: 12px 18px; cursor: pointer; }
.panel { position: fixed; right: 16px; bottom: 16px; width: min(420px, calc(100vw - 32px)); height: min(640px, calc(100vh - 32px)); display: flex; flex-direction: column; background: #fff; color: #111827; border: 1px solid #d1d5db; border-radius: 12px; box-shadow: 0 12px 40px #0003; }
header { display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: #111827; color: #fff; border-radius: 12px 12px 0 0; }
header button { background: none; border: 0; color: #fff; cursor: pointer; }
.log { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 8px; }
.user { align-self: flex-end; background: #dbeafe; border-radius: 10px; padding: 8px 10px; max-width: 85%; }
.step { border-left: 3px solid #059669; background: #f3f4f6; padding: 5px 8px; font-size: 12px; overflow-wrap: anywhere; }
.step.bad { border-color: #dc2626; background: #fef2f2; }
.step b, .meta { font-size: 12px; }
.answer { white-space: pre-wrap; background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 10px; padding: 8px 10px; }
.meta { color: #6b7280; }
.warn { color: #92400e; }
.approval { border: 2px solid #d97706; border-radius: 10px; padding: 10px; }
.approval button { margin: 8px 8px 0 0; padding: 6px 12px; border-radius: 6px; border: 1px solid #9ca3af; background: #fff; cursor: pointer; }
.approval button.go { background: #059669; border-color: #059669; color: #fff; }
footer { border-top: 1px solid #e5e7eb; padding: 8px 12px; }
form { display: flex; gap: 6px; }
input[type=text] { flex: 1; padding: 8px; border: 1px solid #9ca3af; border-radius: 8px; }
form button { background: #1d4ed8; color: #fff; border: 0; border-radius: 8px; padding: 0 14px; cursor: pointer; }
form button:disabled { opacity: .5; }
label { display: flex; gap: 6px; align-items: center; font-size: 12px; margin-top: 6px; }
`;

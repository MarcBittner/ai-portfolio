export default /* css */ `
:host { display: block; font: 14px/1.4 "Segoe UI", system-ui, sans-serif; color: #1c2733; min-width: 0; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input { font: inherit; }
button { border: 1px solid #aab6c2; background: #fff; color: inherit; border-radius: 4px; padding: 6px 12px; min-height: 36px; cursor: pointer; }
button:hover:not(:disabled) { border-color: #14507a; }
button:disabled { color: #6b7885; background: #eef1f4; cursor: not-allowed; }
button.main { background: #14507a; border-color: #14507a; color: #fff; }
button.main:disabled { background: #8fa3b3; border-color: #8fa3b3; color: #fff; }
:focus-visible { outline: 3px solid #e08a00; outline-offset: 1px; }
.bar { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: end; padding: 12px; background: #e9eff4; border: 1px solid #c9d3dc; border-radius: 6px 6px 0 0; }
.where { flex: 1 1 210px; min-width: 0; }
.where b { display: block; font-size: 16px; overflow-wrap: anywhere; }
label { display: grid; gap: 2px; font-size: 12px; color: #44525f; }
input[type=text] { width: 150px; max-width: 100%; padding: 6px 8px; min-height: 36px; border: 1px solid #7d8c99; border-radius: 4px; font-size: 16px; color: #1c2733; font-variant-numeric: tabular-nums; }
.buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.says { padding: 10px 12px; border: 1px solid #c9d3dc; border-top: 0; background: #fff; }
.says p { margin: 0 0 8px; max-width: 115ch; min-height: 2.8em; overflow-wrap: anywhere; }
.says .bad { color: #a01c1c; }
.views { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-bottom: 8px; }
.views label { display: flex; align-items: center; gap: 6px; font-size: 14px; color: inherit; min-height: 28px; cursor: pointer; }
.scroll { overflow: auto; border: 1px solid #c9d3dc; border-top: 0; background: #fff; }
.grid { height: var(--grid-height, 560px); outline-offset: -3px; }
table { border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
.lines { width: 100%; min-width: 440px; font-size: 13px; }
.lines th, .lines td { padding: 3px 10px; text-align: right; border-top: 1px solid #e3e8ec; font-weight: 400; white-space: nowrap; }
.lines th:first-child { text-align: left; }
.lines thead th { color: #44525f; border: 0; }
.lines .short { display: none; }
.lines .over { color: #a01c1c; font-weight: 700; }
.plan { min-width: 100%; }
.plan th, .plan td { height: 40px; padding: 2px 7px; border-bottom: 1px solid #e6eaee; text-align: right; white-space: nowrap; line-height: 1.15; }
.plan thead th { position: sticky; top: 0; z-index: 2; background: #29394a; color: #fff; font-weight: 600; }
.plan thead button { background: none; color: inherit; border: 0; padding: 4px; min-height: 32px; font-weight: 600; }
.plan th:first-child { position: sticky; left: 0; z-index: 1; text-align: left; background: #fff; width: 226px; min-width: 226px; max-width: 226px; border-right: 1px solid #c9d3dc; font-weight: 400; }
.plan thead th:first-child { z-index: 3; background: #29394a; white-space: normal; }
.plan th .name { display: flex; align-items: center; gap: 2px; overflow: hidden; }
.plan th .name span { overflow: hidden; white-space: normal; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; max-height: 34px; }
.plan .d1 .name { padding-left: 10px; } .plan .d2 .name { padding-left: 24px; } .plan .d3 .name { padding-left: 48px; }
.plan .d0, .plan .d1, .plan .d2 { font-weight: 600; } .plan .d0 th, .plan .d1 th, .plan .d2 th { font-weight: 600; }
.plan .d1 td, .plan .d1 th { background: #eef3f7; } .plan .d0 td, .plan .d0 th { background: #dfe8ef; }
.plan .twist { border: 0; background: none; padding: 0; width: 26px; min-height: 30px; flex: none; }
.plan td { cursor: cell; min-width: 82px; }
.plan td small { display: block; font-size: 11px; font-weight: 400; color: #14507a; }
.plan td.sum { border-left: 1px solid #c9d3dc; }
.plan td.closed { background: #f0f0ee; color: #5c6166; }
.plan td.changed { color: #0b4f80; }
.plan td.held { box-shadow: inset 3px 0 #d98a00; }
.plan td.broken { background: #fbdcdc; color: #8c1515; } .plan td.broken small { color: #8c1515; font-weight: 700; }
.plan td.on { outline: 2px solid #14507a; outline-offset: -2px; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 18px; padding: 8px 2px 0; font-size: 12px; color: #44525f; margin: 0; list-style: none; }
.legend i { display: inline-block; width: 14px; height: 12px; margin-right: 5px; vertical-align: -1px; border: 1px solid #c9d3dc; }
@media (max-width: 640px) { .plan th:first-child { width: 150px; min-width: 150px; max-width: 150px; } .plan .d2 .name { padding-left: 6px; } .plan .d3 .name { padding-left: 20px; } .plan th:first-child { font-size: 13px; }
  button, input[type=text] { min-height: 44px; } .views label { min-height: 40px; } .plan .twist { width: 34px; min-height: 34px; } .plan thead button { min-height: 34px; padding: 4px 8px; }
  .lines { min-width: 0; font-size: 12px; } .lines, .lines thead, .lines tbody { display: flex; } .lines thead { flex: 0 0 auto; } .lines tbody { flex: 1; } .lines tr { display: flex; flex-direction: column; flex: 1; }
  .lines th, .lines td, .lines thead th { display: block; padding: 5px 4px; border: 0; border-bottom: 1px solid #e3e8ec; } .lines tbody th:first-child { text-align: right; } .lines .full { display: none; } .lines .short { display: inline; } }
`;

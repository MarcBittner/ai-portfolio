import { basicSetup } from "codemirror";
import { EditorState, StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView, type DecorationSet } from "@codemirror/view";
import type { Span } from "../src/lang";

interface Marks { selected?: Span; error?: Span }
const setMarks = StateEffect.define<Marks>();

const marks = StateField.define<DecorationSet>({
  create: () => Decoration.none,
  update(value, tr) {
    value = value.map(tr.changes);
    for (const e of tr.effects) {
      if (!e.is(setMarks)) continue;
      const ranges = [];
      const clamp = (n: number) => Math.min(n, tr.state.doc.length);
      for (const [span, cls] of [[e.value.selected, "cm-picked"], [e.value.error, "cm-broken"]] as const) {
        if (!span) continue;
        const from = clamp(Math.max(0, Math.min(span.from, span.to - 1))), to = clamp(span.to);
        if (to > from) ranges.push(Decoration.mark({ class: cls }).range(from, to));
      }
      value = Decoration.set(ranges, true);
    }
    return value;
  },
  provide: (f) => EditorView.decorations.from(f),
});

export function createEditor(parent: HTMLElement, onChange: (doc: string) => void, onCursor: (pos: number) => void) {
  const extensions = [
    basicSetup,
    marks,
    EditorView.lineWrapping,
    EditorView.theme({ "&": { height: "100%", fontSize: "12.5px" }, ".cm-scroller": { overflow: "auto" } }, { dark: false }),
    EditorView.updateListener.of((u) => {
      if (u.docChanged) onChange(u.state.doc.toString());
      else if (u.selectionSet && u.transactions.some((t) => t.isUserEvent("select"))) onCursor(u.state.selection.main.head);
    }),
  ];
  const states = new Map<string, EditorState>();
  const view = new EditorView({ parent });
  let current = "";
  return {
    view,
    // Each file keeps its own editor state, so undo history does not leak between files.
    open(file: string, initial: string) {
      if (current) states.set(current, view.state);
      current = file;
      view.setState(states.get(file) ?? EditorState.create({ doc: initial, extensions }));
    },
    mark(m: Marks) { view.dispatch({ effects: setMarks.of(m) }); },
    reveal(pos: number) { view.dispatch({ effects: EditorView.scrollIntoView(Math.min(pos, view.state.doc.length), { y: "nearest" }) }); },
  };
}

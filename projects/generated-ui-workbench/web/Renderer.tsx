import type { ReactElement } from "react";
import type { UiNode } from "./core/schema";
import { Badge, Button, Card, DataTable, Heading, Stack, Text, TextField } from "./components/ui";

const LIBRARY: Record<string, (p: any) => ReactElement> = { Card, Stack, Heading, Text, TextField, Button, Badge, DataTable };

export function Renderer({ node, onSelect }: { node: UiNode; onSelect?: (id: string) => void }): ReactElement {
  const C = LIBRARY[node.type];
  if (!C) return <div className="ui-unknown">Unknown component {node.type} was not rendered</div>;
  return (
    <div data-node-id={node.id} onClick={(e) => { e.stopPropagation(); onSelect?.(node.id); }}>
      <C {...node.props}>{node.children.map((c) => <Renderer key={c.id} node={c} onSelect={onSelect} />)}</C>
    </div>
  );
}

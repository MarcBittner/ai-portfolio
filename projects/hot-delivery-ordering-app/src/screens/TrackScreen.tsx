import { describe, RETURN_SLOTS, STAGES, type Order } from '../domain/orders.ts'
import { dishById } from '../domain/rules.ts'
import { Button, Card, HoldMeter, Row, Text } from '../ui/kit.tsx'

export function TrackScreen({ order, note, onAdvance, onPickup }: {
  order?: Order; note: string; onAdvance: (id: string) => void; onPickup: (id: string, slot: string) => void
}) {
  if (!order) return <Card><Text>No order to track yet. Place one on the Order tab.</Text></Card>
  const d = describe(order)
  const done = order.stage === STAGES.length - 1
  return (
    <>
      {!!note && <Card><Text bold tone="good">{note}</Text></Card>}
      <Card>
        <Text kind="heading">Order {order.id}: {d.stageName}</Text>
        <Text tone="muted">{d.restaurant} to {d.zone}</Text>
        {order.lines.map((l) => <Text key={l.dishId}>{l.qty} × {dishById(l.dishId)!.name}</Text>)}
        <Row>
          {STAGES.map((s, i) => <Text key={s} kind="caption" bold={i === order.stage} tone={i <= order.stage ? 'accent' : 'muted'}>{i < order.stage ? '✓ ' : ''}{s}</Text>)}
        </Row>
        {order.stage < 4 && (
          <>
            <Text bold>{d.holdLeft} min of serving quality left</Text>
            <HoldMeter used={d.holdMin - d.holdLeft} holds={d.holdMin} />
            <Text kind="caption" tone="muted">Expected at your door with {d.spareAtDoor} min to spare.</Text>
          </>
        )}
        <Row><Button label="Move to next step" variant="secondary" disabled={done || (order.stage === 4 && !order.returnSlot)} onPress={() => onAdvance(order.id)} /></Row>
        <Text kind="caption" tone="muted">In a live service the kitchen and driver move these steps. Here you can.</Text>
      </Card>
      <Card>
        <Text kind="heading">Return the vessels</Text>
        <Text tone="muted">{done ? `All ${d.vessels} back. $${d.deposit} deposit refunded.` : `${d.vessels} vessel(s), $${d.deposit} deposit. Choose a pickup time.`}</Text>
        <Row>
          {RETURN_SLOTS.map((slot) => (
            <Button key={slot} label={slot} variant="secondary" disabled={done} selected={order.returnSlot === slot} onPress={() => onPickup(order.id, slot)} />
          ))}
        </Row>
      </Card>
    </>
  )
}

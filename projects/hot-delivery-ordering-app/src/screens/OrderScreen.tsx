import { useRef, useState } from 'react'
import { Switch, View, useWindowDimensions } from 'react-native'
import { newKey, placeOrder } from '../api.ts'
import { dishes, restaurants, zones } from '../domain/menu.ts'
import type { Order } from '../domain/orders.ts'
import { fit, quote, VESSEL_DEPOSIT, type Line } from '../domain/rules.ts'
import { Button, Card, FitPill, HoldMeter, Row, Text } from '../ui/kit.tsx'
import { useTheme } from '../ui/theme.ts'

export function OrderScreen({ onPlaced }: { onPlaced: (order: Order, note: string) => void }) {
  const t = useTheme()
  const wide = useWindowDimensions().width >= 860
  const [zoneId, setZone] = useState('midtown')
  const [restaurantId, setRestaurant] = useState('harbor')
  const [lines, setLines] = useState<Line[]>([])
  const [weak, setWeak] = useState(false)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const key = useRef('')

  const q = quote(restaurantId, zoneId, lines)
  const change = (next: Line[]) => {
    key.current = ''
    setError('')
    setLines(next)
  }
  const setQty = (dishId: string, qty: number) => {
    const rest = lines.filter((l) => l.dishId !== dishId)
    change(qty < 1 ? rest : lines.some((l) => l.dishId === dishId) ? lines.map((l) => (l.dishId === dishId ? { dishId, qty } : l)) : [...lines, { dishId, qty }])
  }

  const submit = async () => {
    key.current ||= newKey()
    setBusy('Sending your order…')
    setError('')
    try {
      const { order, replayed } = await placeOrder({ restaurantId, zoneId, lines }, key.current, weak, () => setBusy('No answer. Sending the same order again…'))
      key.current = ''
      setLines([])
      onPlaced(order, replayed ? 'The first reply was lost. The retry found the same order, so there is 1 order, not 2.' : 'Order received.')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy('')
    }
  }

  return (
    <View style={{ flexDirection: wide ? 'row' : 'column', gap: t.space.l, alignItems: 'stretch' }}>
      <View style={{ flex: wide ? 3 : undefined, gap: t.space.m }}>
        <Card>
          <Text kind="heading">Deliver to</Text>
          <Row>
            {zones.map((z) => (
              <Button key={z.id} label={z.name} variant="secondary" selected={z.id === zoneId} onPress={() => { key.current = ''; setError(''); setZone(z.id) }} />
            ))}
          </Row>
          <Text kind="heading">From</Text>
          <Row>
            {restaurants.map((r) => (
              <Button key={r.id} label={r.name} variant="secondary" selected={r.id === restaurantId} onPress={() => { setRestaurant(r.id); change([]) }} />
            ))}
          </Row>
          <Text tone="muted">{restaurants.find((r) => r.id === restaurantId)!.style}. {q.sealedMin} min from sealed vessel to your table.</Text>
        </Card>
        {dishes.filter((d) => d.restaurantId === restaurantId).map((d) => {
          const f = fit(d, zoneId)
          const qty = lines.find((l) => l.dishId === d.id)?.qty ?? 0
          return (
            <Card key={d.id}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Text bold>{d.name}</Text>
                <Text bold>${d.price}</Text>
              </Row>
              <Row style={{ justifyContent: 'space-between' }}>
                <Text kind="caption" tone="muted">{d.vessel} · stays at its best {d.holdMin} min</Text>
                <FitPill {...f} />
              </Row>
              <Row>
                <Button label="Add" accessibilityLabel={`Add ${d.name}`} disabled={f.fit === 'too far' || qty >= 9} onPress={() => setQty(d.id, qty + 1)} />
                {qty > 0 && <Button label="Remove" accessibilityLabel={`Remove ${d.name}`} variant="secondary" onPress={() => setQty(d.id, qty - 1)} />}
                {qty > 0 && <Text bold>{qty} in basket</Text>}
              </Row>
            </Card>
          )
        })}
      </View>
      <View style={{ flex: wide ? 2 : undefined }}>
        <Card>
          <Text kind="heading">Basket</Text>
          {lines.length === 0 && <Text tone="muted">Add a dish to see whether it arrives at serving quality.</Text>}
          {lines.map((l) => (
            <Text key={l.dishId}>{l.qty} × {dishes.find((d) => d.id === l.dishId)!.name}</Text>
          ))}
          {lines.length > 0 && (
            <>
              <Text kind="caption" tone="muted">Most delicate dish holds {q.holdMin} min. The trip takes {q.sealedMin} min.</Text>
              <HoldMeter used={q.sealedMin} holds={q.holdMin} />
              <Text>Food ${q.food} + refundable deposit ${q.deposit} ({q.vessels} × ${VESSEL_DEPOSIT})</Text>
              <Text bold>Total ${q.total}</Text>
              {q.tooFar.length > 0 && <Text tone="bad" bold>Remove {q.tooFar.join(', ')}: it will not hold to this area.</Text>}
            </>
          )}
          <Row>
            <Switch accessibilityLabel="Simulate weak signal" value={weak} onValueChange={setWeak} trackColor={{ true: t.color.accent, false: t.color.line }} />
            <Text>Simulate weak signal</Text>
          </Row>
          <Button label="Place order" disabled={!lines.length || q.tooFar.length > 0 || !!busy} onPress={submit} />
          {!!busy && <Text tone="muted">{busy}</Text>}
          {!!error && <Text tone="bad" bold>{error}</Text>}
        </Card>
      </View>
    </View>
  )
}

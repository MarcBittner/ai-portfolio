import { ScrollView, View } from 'react-native'
import { describe, STAGES, type Order } from '../domain/orders.ts'
import { TIGHT_MIN } from '../domain/rules.ts'
import { Button, Card, Pill, Row, Text } from '../ui/kit.tsx'
import { useTheme } from '../ui/theme.ts'

const widths = [70, 190, 100, 140, 130, 190]

export function DispatchScreen({ orders, onAdvance, onReset }: { orders: Order[]; onAdvance: (id: string) => void; onReset: () => void }) {
  const t = useTheme()
  const rows = orders.map((o) => ({ o, d: describe(o) })).sort((a, b) => Number(a.o.stage >= 4) - Number(b.o.stage >= 4) || a.d.spareAtDoor - b.d.spareAtDoor)
  const open = rows.filter((r) => r.o.stage < 4)
  const vesselsOut = rows.filter((r) => r.o.stage === 4).reduce((n, r) => n + r.d.vessels, 0)
  const line = { flexDirection: 'row' as const, alignItems: 'center' as const, gap: t.space.s, paddingVertical: t.space.s, borderBottomWidth: 1, borderColor: t.color.line }
  const cell = (i: number, child: React.ReactNode) => <View key={i} style={{ width: widths[i], alignItems: 'flex-start' }}>{child}</View>
  return (
    <>
      <Row>
        <Card style={{ flexGrow: 1 }}><Text kind="title">{open.length}</Text><Text tone="muted">orders in progress</Text></Card>
        <Card style={{ flexGrow: 1 }}><Text kind="title">{open.filter((r) => r.d.spareAtDoor < TIGHT_MIN).length}</Text><Text tone="muted">with under {TIGHT_MIN} min spare</Text></Card>
        <Card style={{ flexGrow: 1 }}><Text kind="title">{vesselsOut}</Text><Text tone="muted">vessels at customers</Text></Card>
      </Row>
      <Card>
        <Row style={{ justifyContent: 'space-between' }}>
          <Text kind="heading">Tightest orders first</Text>
          <Button label="Reset sample data" variant="secondary" onPress={onReset} />
        </Row>
        <ScrollView horizontal>
          <View>
            <View style={line}>
              {['Order', 'Kitchen and area', 'Spare', 'Stage', 'Pickup', 'Action'].map((h, i) => cell(i, <Text kind="caption" tone="muted" bold>{h}</Text>))}
            </View>
            {rows.map(({ o, d }) => (
              <View key={o.id} style={line}>
                {cell(0, <Text bold>{o.id}</Text>)}
                {cell(1, <Text>{d.restaurant}, {d.zone}</Text>)}
                {cell(2, <Pill tone={d.spareAtDoor < TIGHT_MIN ? 'warn' : 'good'} label={`${d.spareAtDoor} min`} />)}
                {cell(3, <Text>{d.stageName}</Text>)}
                {cell(4, <Text kind="caption">{o.returnSlot ?? 'Not chosen'}</Text>)}
                {cell(5, o.stage < STAGES.length - 1
                  ? <Button label={`Mark ${STAGES[o.stage + 1].toLowerCase()}`} accessibilityLabel={`Mark ${o.id} ${STAGES[o.stage + 1].toLowerCase()}`} variant="secondary" disabled={o.stage === 4 && !o.returnSlot} onPress={() => onAdvance(o.id)} />
                  : <Text tone="good">Closed</Text>)}
              </View>
            ))}
          </View>
        </ScrollView>
      </Card>
    </>
  )
}

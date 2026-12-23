import { useCallback, useEffect, useState } from 'react'
import { SafeAreaView, ScrollView, View } from 'react-native'
import { advanceOrder, choosePickup, listOrders, resetData } from './src/api.ts'
import type { Order } from './src/domain/orders.ts'
import { DispatchScreen } from './src/screens/DispatchScreen.tsx'
import { KitScreen } from './src/screens/KitScreen.tsx'
import { OrderScreen } from './src/screens/OrderScreen.tsx'
import { TrackScreen } from './src/screens/TrackScreen.tsx'
import { Button, Row, Text } from './src/ui/kit.tsx'
import { ThemeContext, themes, type ThemeName } from './src/ui/theme.ts'

const tabs = ['Order', 'Track', 'Dispatch', 'Design kit'] as const

export default function App() {
  const [tab, setTab] = useState<(typeof tabs)[number]>('Order')
  const [themeName, setTheme] = useState<ThemeName>('Brand')
  const [orders, setOrders] = useState<Order[]>([])
  const [mine, setMine] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const t = themes[themeName]

  const run = useCallback(async (work: () => Promise<unknown>) => {
    setError('')
    try {
      await work()
    } catch (e) {
      setError((e as Error).message)
    }
    try {
      setOrders((await listOrders()).orders)
    } catch {
      setError('Cannot reach the kitchen. Check the connection and try again.')
    }
  }, [])

  useEffect(() => { run(async () => {}) }, [run, tab])

  const advance = (id: string) => run(() => advanceOrder(id))

  return (
    <ThemeContext.Provider value={t}>
      <SafeAreaView style={{ flex: 1, backgroundColor: t.color.page }}>
        <ScrollView contentContainerStyle={{ padding: t.space.l, alignItems: 'center' }}>
          <View style={{ width: '100%', maxWidth: 1040, gap: t.space.m }}>
            <View>
              <Text kind="title">Restaurant dinner, still at its best when it lands</Text>
              <Text tone="muted">Order in sealed, reusable vessels. Every dish is checked against the trip before you can buy it. Sample data.</Text>
            </View>
            <Row>
              {tabs.map((name) => <Button key={name} label={name} variant="secondary" selected={name === tab} onPress={() => setTab(name)} />)}
            </Row>
            {!!error && <Text tone="bad" bold>{error}</Text>}
            {tab === 'Order' && <OrderScreen onPlaced={(order, message) => { setMine(order.id); setNote(message); setTab('Track') }} />}
            {tab === 'Track' && (
              <TrackScreen order={orders.find((o) => o.id === mine)} note={note} onAdvance={advance} onPickup={(id, slot) => run(() => choosePickup(id, slot))} />
            )}
            {tab === 'Dispatch' && <DispatchScreen orders={orders} onAdvance={advance} onReset={() => run(async () => { await resetData(); setMine(''); setNote('') })} />}
            {tab === 'Design kit' && <KitScreen name={themeName} onTheme={setTheme} />}
          </View>
        </ScrollView>
      </SafeAreaView>
    </ThemeContext.Provider>
  )
}

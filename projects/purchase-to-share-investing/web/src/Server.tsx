import { StyleSheet, Text, View } from 'react-native';
import { money, type State } from './api';
import type { Act } from './Phone';
import { Button, C, Card, s } from './ui';

const BROKER = [
  ['up', 'Broker up'],
  ['down', 'Broker down'],
  ['lost-reply', 'Reply lost'],
] as const;

export default function Server({ state, act }: { state: State; act: Act }) {
  const pay = (kind: string) => act('/sandbox/purchase', 'POST', { kind });
  const r = state.reconciliation;
  const stuck = state.purchases.filter((x) => x.status === 'failed' || x.status === 'needs-match');
  return (
    <View style={v.column}>
      <Card title="1. Pay with the card">
        <View style={s.row}>
          {state.shops.map((shop) => (
            <Button key={shop.key} label={`${shop.label} ${money(shop.amountCents)}`} onPress={() => pay(shop.key)} />
          ))}
        </View>
        <Text style={s.soft}>Then try what a real bank does:</Text>
        <View style={s.row}>
          <Button label="Send last purchase again" quiet onPress={() => pay('resend')} />
          <Button label="Send a forged purchase" quiet onPress={() => pay('forged')} />
        </View>
      </Card>

      <Card title="2. Break the broker">
        <View style={s.row}>
          {BROKER.map(([mode, label]) => (
            <Button key={mode} label={label} quiet on={state.broker === mode} onPress={() => act('/broker', 'POST', { mode })} />
          ))}
        </View>
        <View style={[v.check, { backgroundColor: r.ok ? C.tint : C.redTint }]} testID="reconciliation">
          <Text style={[s.text, { color: r.ok ? C.green : C.red }]}>
            {r.ok
              ? `Books match: ${r.brokerOrders} broker orders, ${r.ledgerEntries} ledger entries`
              : `Books differ: ${r.brokerOrders} broker orders, ${r.ledgerEntries} ledger entries. Not yet posted: ${r.missingFromLedger.join(', ')}`}
          </Text>
        </View>
      </Card>

      {stuck.length ? (
        <Card title="Needs a person">
          {stuck.map((x) => (
            <View key={x.id} style={v.item}>
              <Text style={s.text}>
                {x.descriptor} · {money(x.amountCents)}
              </Text>
              <Text style={s.soft}>{x.note}</Text>
              <View style={s.row}>
                {x.status === 'failed' ? (
                  <Button label="Replay" onPress={() => act(`/purchases/${x.id}/replay`, 'POST', {})} />
                ) : (
                  state.rules.map((b) => (
                    <Button key={b.brandId} label={`It is ${b.name}`} quiet onPress={() => act(`/purchases/${x.id}/replay`, 'POST', { brandId: b.brandId })} />
                  ))
                )}
              </View>
            </View>
          ))}
        </Card>
      ) : null}

      <Card title="3. What the server did">
        {state.purchases.slice(0, 4).map((x) => (
          <View key={x.id} style={v.item}>
            <Text style={[s.text, v.bold]}>{x.descriptor}</Text>
            {x.trail.map((t, i) => (
              <View key={i} style={v.step}>
                <Text style={[v.stepName, { color: t.ok ? C.green : C.red }]}>{t.step}</Text>
                <Text style={[s.soft, s.grow]}>{t.detail}</Text>
              </View>
            ))}
          </View>
        ))}
      </Card>
    </View>
  );
}

const v = StyleSheet.create({
  column: { gap: 12 },
  check: { borderRadius: 8, padding: 10 },
  item: { borderTopWidth: 1, borderColor: C.line, paddingTop: 8, gap: 4 },
  bold: { fontWeight: '600' },
  step: { flexDirection: 'row', gap: 8 },
  stepName: { width: 92, flexShrink: 0, fontSize: 13, fontWeight: '700' },
});

import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { money, type State } from './api';
import { Button, C, s } from './ui';

export type Act = (path: string, method: string, body?: unknown) => void;

const AMOUNTS = [100, 200, 500, 1000];
const CAPS = [500, 2500, 10000];
const BADGE = {
  invested: ['Invested', C.green, C.tint],
  queued: ['Working', C.amber, C.amberTint],
  'needs-match': ['Which shop?', C.amber, C.amberTint],
  skipped: ['Not invested', C.soft, '#eef1ef'],
  failed: ['Failed', C.red, C.redTint],
} as const;

export default function Phone({ state, act }: { state: State; act: Act }) {
  const [tab, setTab] = useState<'activity' | 'rules'>('activity');
  const value = state.holdings.reduce((n, h) => n + h.valueCents, 0);
  const owned = state.holdings.filter((h) => h.investedCents > 0);
  return (
    <View style={p.phone} testID="phone">
      <Text style={s.soft}>Your shares</Text>
      <Text style={p.total} testID="total">{money(value)}</Text>
      <Text style={s.soft}>
        {money(state.monthCents)} of {money(state.monthlyCapCents)} invested this month
      </Text>
      <View style={s.row}>
        {owned.map((h) => (
          <View key={h.brandId} style={p.holding}>
            <Text style={p.ticker}>{h.ticker}</Text>
            <Text style={s.soft}>{h.shares.toFixed(4)} sh</Text>
          </View>
        ))}
      </View>
      <View style={s.row}>
        <Button label="Activity" quiet on={tab === 'activity'} onPress={() => setTab('activity')} />
        <Button label="Auto-invest rules" quiet on={tab === 'rules'} onPress={() => setTab('rules')} />
      </View>
      {tab === 'activity' ? (
        state.purchases.slice(0, 6).map((x) => {
          const [label, colour, back] = BADGE[x.status];
          return (
            <View key={x.id} style={p.item}>
              <View style={s.between}>
                <Text style={[s.text, s.grow, p.bold]}>{x.shop ?? x.descriptor}</Text>
                <Text style={s.text}>{money(x.amountCents)}</Text>
              </View>
              <Text style={[p.badge, { color: colour, backgroundColor: back }]}>{label}</Text>
              <Text style={s.soft}>{x.note}</Text>
            </View>
          );
        })
      ) : (
        <View style={p.list}>
          {state.rules.map((r) => (
            <View key={r.brandId} style={p.item} testID={`rule-${r.brandId}`}>
              <Text style={[s.text, p.bold]}>{r.name}</Text>
              <View style={s.row}>
                {AMOUNTS.map((a) => (
                  <Button key={a} label={`$${a / 100}`} quiet on={r.amountCents === a} onPress={() => act(`/rules/${r.brandId}`, 'PUT', { amountCents: a, paused: r.paused })} />
                ))}
                <Button label={r.paused ? 'Paused' : 'Pause'} quiet on={r.paused} onPress={() => act(`/rules/${r.brandId}`, 'PUT', { amountCents: r.amountCents, paused: !r.paused })} />
              </View>
            </View>
          ))}
          <Text style={[s.text, p.bold]}>Monthly limit</Text>
          <View style={s.row}>
            {CAPS.map((c) => (
              <Button key={c} label={`$${c / 100}`} quiet on={state.monthlyCapCents === c} onPress={() => act('/cap', 'PUT', { monthlyCapCents: c })} />
            ))}
          </View>
        </View>
      )}
    </View>
  );
}

const p = StyleSheet.create({
  phone: { backgroundColor: '#fff', borderRadius: 28, borderWidth: 6, borderColor: C.ink, padding: 16, gap: 10 },
  total: { fontSize: 34, fontWeight: '800', color: C.ink },
  holding: { backgroundColor: C.tint, borderRadius: 10, paddingVertical: 6, paddingHorizontal: 10 },
  ticker: { fontWeight: '700', color: C.green, fontSize: 13 },
  list: { gap: 10 },
  item: { borderTopWidth: 1, borderColor: C.line, paddingTop: 8, gap: 4 },
  bold: { fontWeight: '600' },
  badge: { alignSelf: 'flex-start', fontSize: 12, fontWeight: '700', borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2 },
});

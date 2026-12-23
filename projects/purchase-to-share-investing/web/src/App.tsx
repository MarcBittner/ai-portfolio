import { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { call, signIn, type State } from './api';
import Phone, { type Act } from './Phone';
import Server from './Server';
import { Button, C, s } from './ui';

export default function App() {
  const [state, setState] = useState<State>();
  const [message, setMessage] = useState('');
  const wide = useWindowDimensions().width >= 860;

  const load = useCallback(async () => setState(await call<State>('/state')), []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const poll = async () => {
      await load().catch((e: Error) => setMessage(e.message));
      if (!stopped) timer = setTimeout(poll, 900);
    };
    signIn().then(poll, (e: Error) => setMessage(e.message));
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [load]);

  const act: Act = (path, method, body) => {
    setMessage('');
    call(path, method, body)
      .then(load)
      .catch((e: Error) => setMessage(e.message));
  };

  const startOver = () => {
    sessionStorage.removeItem('token');
    window.location.reload();
  };

  return (
    <ScrollView contentContainerStyle={a.page} style={a.scroll}>
      <View style={a.head}>
        <Text accessibilityRole="header" style={a.title}>
          Buy a coffee, own a slice of the coffee shop
        </Text>
        <Text style={s.text}>
          Each card purchase at a listed brand buys a little of its stock. Pay at a shop, then break things and check that nobody is charged twice. Shops, shares and money are invented.
        </Text>
        <View style={s.row}>
          <Button label="Start over" quiet onPress={startOver} />
          {message ? (
            <Text accessibilityRole="alert" style={a.alert}>
              {message}
            </Text>
          ) : null}
        </View>
      </View>
      {state ? (
        <View style={[a.columns, wide && a.wide]}>
          <View style={wide ? a.left : undefined}>
            <Phone state={state} act={act} />
          </View>
          <View style={wide ? a.right : undefined}>
            <Server state={state} act={act} />
          </View>
        </View>
      ) : (
        <Text style={s.soft}>Opening your demo account…</Text>
      )}
    </ScrollView>
  );
}

const a = StyleSheet.create({
  scroll: { width: '100%' },
  page: { width: '100%', maxWidth: 1040, alignSelf: 'center', padding: 12, gap: 14 },
  head: { gap: 8 },
  title: { fontSize: 24, fontWeight: '800', color: C.ink },
  alert: { color: C.red, fontWeight: '700', fontSize: 14, flexShrink: 1 },
  columns: { gap: 14 },
  wide: { flexDirection: 'row', alignItems: 'flex-start' },
  left: { width: 380 },
  right: { flex: 1 },
});

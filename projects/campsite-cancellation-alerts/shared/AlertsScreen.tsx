import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { newId, type Client } from './api';
import { CAMPGROUNDS, DEFAULT_STAY, findCampground } from './catalog';
import { formatNight, nights, openSites, type AlertRequest, type VisitorState } from './domain';

interface Props {
  client: Client;
  stay?: { checkIn: string; checkOut: string };
  refreshKey?: number;
  onSent?: () => void;
}

/** The camper's Alerts screen. The iOS and Android app and the website's phone preview render this one component. */
export function AlertsScreen({ client, stay = DEFAULT_STAY, refreshKey = 0, onSent }: Props) {
  const [state, setState] = useState<VisitorState | null>(null);
  const [offline, setOffline] = useState(false);
  const [queue, setQueue] = useState<AlertRequest[]>([]);
  const [status, setStatus] = useState('Loading');
  const sending = useRef(false);

  const load = useCallback(async () => {
    try {
      setState(await client.state());
      setStatus('Up to date');
    } catch {
      setStatus('No connection. Showing the saved copy.');
    }
  }, [client]);

  useEffect(() => {
    if (!offline) void load();
  }, [load, offline, refreshKey]);

  useEffect(() => {
    if (offline || queue.length === 0 || sending.current) return;
    sending.current = true;
    client
      .send(queue)
      .then((next) => {
        setState(next);
        setQueue((q) => q.filter((r) => !queue.includes(r)));
        setStatus(`Synced ${queue.length} saved request(s)`);
        onSent?.();
      })
      .catch(() => setStatus('Sync failed. Your requests are kept.'))
      .finally(() => {
        sending.current = false;
      });
  }, [client, offline, queue, onSent]);

  const stayNights = nights(stay.checkIn, stay.checkOut);
  const wanted = (slug: string) =>
    [...(state?.alerts ?? []), ...queue].some((a) => a.slug === slug && a.checkIn === stay.checkIn && a.checkOut === stay.checkOut);
  const soldOut = state
    ? CAMPGROUNDS.filter((c) => stayNights.length > 0 && openSites(state, c.slug, stayNights).length === 0 && !wanted(c.slug))
    : [];
  const notice = state?.notices[0];

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content}>
      <View style={s.row}>
        <Text style={s.title}>Alerts</Text>
        <View style={s.toggle}>
          <Text style={s.muted}>Offline</Text>
          <Switch
            accessibilityLabel="Offline"
            value={offline}
            onValueChange={(v) => setOffline(v)}
            trackColor={{ false: '#c9c3b2', true: '#1c6b3a' }}
            thumbColor="#ffffff"
          />
        </View>
      </View>
      <Text style={s.muted} accessibilityLiveRegion="polite">
        {offline ? 'Offline. Showing the saved copy.' : status}
      </Text>

      {notice && (
        <View style={s.notice}>
          <Text style={s.noticeTitle}>{notice.title}</Text>
          <Text style={s.noticeBody}>{notice.body}</Text>
        </View>
      )}

      <Text style={s.heading}>My alerts</Text>
      {!state?.alerts.length && queue.length === 0 && <Text style={s.muted}>None yet.</Text>}
      {state?.alerts.map((a) => (
        <View key={a.id} style={s.card}>
          <Text style={s.name}>{findCampground(a.slug)?.name}</Text>
          <Text style={s.muted}>
            {formatNight(a.checkIn)} to {formatNight(a.checkOut)}
          </Text>
          <Text style={a.status === 'offered' ? s.good : s.wait}>
            {a.status === 'offered' ? `Site ${a.site} held for you` : 'Waiting for a cancellation'}
          </Text>
        </View>
      ))}
      {queue.map((q) => (
        <View key={q.id} style={s.card}>
          <Text style={s.name}>{findCampground(q.slug)?.name}</Text>
          <Text style={s.wait}>Saved on this phone, waiting to sync</Text>
        </View>
      ))}

      <Text style={s.heading}>
        Sold out {formatNight(stay.checkIn)} to {formatNight(stay.checkOut)}
      </Text>
      {soldOut.map((c) => (
        <View key={c.slug} style={[s.card, s.row]}>
          <Text style={s.name}>{c.name}</Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`Alert me for ${c.name}`}
            style={s.button}
            onPress={() => setQueue((q) => [...q, { id: newId(), slug: c.slug, ...stay }])}
          >
            <Text style={s.buttonText}>Alert me</Text>
          </Pressable>
        </View>
      ))}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f6f4ee' },
  content: { padding: 16, gap: 8 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  title: { fontSize: 24, fontWeight: '700', color: '#17301f' },
  heading: { fontSize: 15, fontWeight: '700', color: '#17301f', marginTop: 10 },
  muted: { fontSize: 13, color: '#5b665e' },
  card: { backgroundColor: '#ffffff', borderRadius: 10, padding: 12, borderWidth: 1, borderColor: '#e2ddd0' },
  name: { fontSize: 15, fontWeight: '600', color: '#17301f', flexShrink: 1 },
  wait: { fontSize: 13, color: '#8a5a00' },
  good: { fontSize: 13, color: '#1c6b3a', fontWeight: '700' },
  notice: { backgroundColor: '#17301f', borderRadius: 12, padding: 12 },
  noticeTitle: { color: '#ffffff', fontWeight: '700', fontSize: 15 },
  noticeBody: { color: '#d7e6da', fontSize: 13 },
  button: { backgroundColor: '#1c6b3a', borderRadius: 8, paddingVertical: 8, paddingHorizontal: 12 },
  buttonText: { color: '#ffffff', fontWeight: '600', fontSize: 13 },
});

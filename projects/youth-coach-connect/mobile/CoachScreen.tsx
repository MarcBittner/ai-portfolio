import { useState } from 'react';
import { Linking, Pressable, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { TOPICS, type CoachingRequest, type Topic } from '../shared/types';
import { deliver, type Pending, type Transport } from './outbox';

interface Props {
  send: (dropReply: boolean) => Transport;
  requests: CoachingRequest[];
  onChange: () => void;
}

export function CoachScreen({ send, requests, onChange }: Props) {
  const [topic, setTopic] = useState<Topic>(TOPICS[0]);
  const [message, setMessage] = useState('I have three exams this week and I cannot stop worrying.');
  const [poorSignal, setPoorSignal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Pending | null>(null);
  const [status, setStatus] = useState('');
  const [sentId, setSentId] = useState('');
  const mine = requests.find((r) => r.id === sentId);

  async function run(pending: Pending) {
    setBusy(true);
    setStatus('Sending…');
    setSentId('');
    const result = await deliver(pending, send(poorSignal));
    setBusy(false);
    setSaved(result.state === 'saved' ? result.pending : null);
    if (result.state === 'delivered') {
      setSentId(result.request.id);
      setStatus(
        `A ${result.request.assignedTo} has your request ${result.request.id}.` +
          (result.attempts > 1 ? ` It took ${result.attempts} tries and was saved once.` : ''),
      );
    } else if (result.state === 'saved') {
      setStatus('Not sent yet. Your message is kept on this phone.');
    } else setStatus(result.reason);
    onChange();
  }

  return (
    <View style={s.phone}>
      <Text accessibilityRole="header" style={s.title}>Talk to a coach</Text>
      <Text style={s.label}>What is it about?</Text>
      <View style={s.chips}>
        {TOPICS.map((t) => (
          <Pressable key={t} accessibilityRole="button" aria-pressed={t === topic} onPress={() => setTopic(t)} style={[s.chip, t === topic && s.chipOn]}>
            <Text style={t === topic ? s.onText : s.text}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={s.label}>Your message</Text>
      <TextInput accessibilityLabel="Your message" multiline numberOfLines={4} maxLength={500} value={message} onChangeText={setMessage} style={s.input} />
      <View style={s.row}>
        <Switch accessibilityLabel="Simulate poor signal" value={poorSignal} onValueChange={setPoorSignal} />
        <Text style={s.text}>Simulate poor signal</Text>
      </View>
      <Pressable
        accessibilityRole="button"
        disabled={busy}
        onPress={() => run({ key: `${Date.now()}-${Math.random().toString(36).slice(2)}`, body: { topic, message }, attempts: 0 })}
        style={[s.button, busy && s.dim]}
      >
        <Text style={s.onText}>Ask for a coach</Text>
      </Pressable>
      <View accessibilityLiveRegion="polite" aria-live="polite">
        {status ? <Text style={s.status}>{status}</Text> : null}
        {mine?.reply ? <Text style={s.reply}>{mine.assignedTo}: {mine.reply}</Text> : null}
      </View>
      {saved ? (
        <Pressable accessibilityRole="button" disabled={busy} onPress={() => run(saved)} style={s.button}>
          <Text style={s.onText}>Send saved message</Text>
        </Pressable>
      ) : null}
      <View style={s.crisis}>
        <Text style={s.text}>In danger or thinking about ending your life? Do not wait for a reply.</Text>
        <Pressable accessibilityRole="link" onPress={() => Linking.openURL('tel:988')}>
          <Text style={s.link}>Call or text 988</Text>
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  phone: { backgroundColor: '#fff', borderRadius: 28, borderWidth: 8, borderColor: '#1f2340', padding: 16, gap: 10 },
  title: { fontSize: 22, fontWeight: '700', color: '#1f2340' },
  label: { fontSize: 14, fontWeight: '600', color: '#1f2340' },
  text: { fontSize: 14, color: '#1f2340' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { borderWidth: 1, borderColor: '#5b4bd6', borderRadius: 18, paddingVertical: 8, paddingHorizontal: 12 },
  chipOn: { backgroundColor: '#5b4bd6' },
  onText: { color: '#fff', fontSize: 14, fontWeight: '600', textAlign: 'center' },
  input: { borderWidth: 1, borderColor: '#8a8fb0', borderRadius: 10, padding: 10, fontSize: 15, minHeight: 84, maxWidth: '100%' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  button: { backgroundColor: '#5b4bd6', borderRadius: 12, padding: 14 },
  dim: { opacity: 0.6 },
  status: { fontSize: 15, color: '#1f2340', backgroundColor: '#eef0ff', borderRadius: 10, padding: 10 },
  reply: { fontSize: 15, color: '#10331f', backgroundColor: '#e2f6e9', borderRadius: 10, padding: 10, marginTop: 8 },
  crisis: { borderTopWidth: 1, borderColor: '#d8daea', paddingTop: 10, gap: 4 },
  link: { color: '#a1122f', fontWeight: '700', fontSize: 15 },
});

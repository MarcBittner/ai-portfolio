import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

export const C = { ink: '#14231d', soft: '#5b6b64', line: '#dde3df', green: '#0b6b4f', tint: '#e5f2ec', red: '#a12a2a', redTint: '#fbeaea', amber: '#8a5a00', amberTint: '#fdf2dc' };

export function Button({ label, onPress, on, quiet }: { label: string; onPress: () => void; on?: boolean; quiet?: boolean }) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ selected: !!on }} onPress={onPress} style={[s.button, quiet && s.quiet, on && s.on]}>
      <Text style={[s.buttonText, quiet && s.quietText, on && s.onText]}>{label}</Text>
    </Pressable>
  );
}

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <View style={s.card}>
      {title ? (
        <Text accessibilityRole="header" style={s.title}>
          {title}
        </Text>
      ) : null}
      {children}
    </View>
  );
}

export const s = StyleSheet.create({
  card: { backgroundColor: '#fff', borderRadius: 14, borderWidth: 1, borderColor: C.line, padding: 14, gap: 8 },
  title: { fontSize: 16, fontWeight: '700', color: C.ink },
  text: { fontSize: 14, color: C.ink },
  soft: { fontSize: 13, color: C.soft },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' },
  between: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  grow: { flexShrink: 1, flexGrow: 1 },
  button: { backgroundColor: C.green, borderRadius: 8, borderWidth: 1, borderColor: C.green, paddingVertical: 8, paddingHorizontal: 12 },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 13 },
  quiet: { backgroundColor: '#fff', borderColor: C.line },
  quietText: { color: C.ink },
  on: { backgroundColor: C.tint, borderColor: C.green },
  onText: { color: C.green },
});

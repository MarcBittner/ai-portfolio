import type { ReactNode } from 'react'
import { Pressable, Text as RNText, View, type StyleProp, type TextStyle, type ViewStyle } from 'react-native'
import type { Fit } from '../domain/rules.ts'
import { useTheme, type Theme } from './theme.ts'

type Tone = 'ink' | 'muted' | 'good' | 'warn' | 'bad' | 'accent'

export function Text({ kind = 'body', tone = 'ink', bold, style, children }: {
  kind?: keyof Theme['type']; tone?: Tone; bold?: boolean; style?: StyleProp<TextStyle>; children: ReactNode
}) {
  const t = useTheme()
  const heading = kind === 'title' || kind === 'heading'
  return (
    <RNText
      accessibilityRole={heading ? 'header' : undefined}
      style={[{ fontSize: t.type[kind], color: t.color[tone], fontWeight: bold || heading ? '700' : '400', flexShrink: 1 }, style]}
    >
      {children}
    </RNText>
  )
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const t = useTheme()
  return (
    <View style={[{ backgroundColor: t.color.card, borderColor: t.color.line, borderWidth: 1, borderRadius: t.radius, padding: t.space.l, gap: t.space.s }, style]}>
      {children}
    </View>
  )
}

export function Row({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const t = useTheme()
  return <View style={[{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: t.space.s }, style]}>{children}</View>
}

export function Button({ label, onPress, variant = 'primary', disabled, selected, accessibilityLabel }: {
  label: string; onPress: () => void; variant?: 'primary' | 'secondary'; disabled?: boolean; selected?: boolean; accessibilityLabel?: string
}) {
  const t = useTheme()
  const filled = variant === 'primary' || selected
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled, selected }}
      aria-pressed={selected}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => ({
        minHeight: 44, justifyContent: 'center', alignItems: 'center', paddingHorizontal: t.space.l,
        borderRadius: t.radius, borderWidth: 1, borderColor: t.color.accent,
        backgroundColor: filled ? t.color.accent : 'transparent',
        opacity: disabled ? 0.4 : pressed ? 0.75 : 1,
      })}
    >
      <RNText style={{ color: filled ? t.color.onAccent : t.color.accent, fontWeight: '700', fontSize: t.type.body }}>{label}</RNText>
    </Pressable>
  )
}

export function Pill({ tone, label }: { tone: Tone; label: string }) {
  const t = useTheme()
  return (
    <View style={{ borderWidth: 1, borderColor: t.color[tone], borderRadius: 99, paddingHorizontal: t.space.s, paddingVertical: 2 }}>
      <Text kind="caption" tone={tone} bold>{label}</Text>
    </View>
  )
}

const fitTone = { holds: 'good', tight: 'warn', 'too far': 'bad' } as const

export function FitPill({ fit, margin }: { fit: Fit; margin: number }) {
  const label = fit === 'too far' ? `Too far: ${-margin} min short` : `${fit === 'tight' ? 'Tight' : 'Holds'}: ${margin} min spare`
  return <Pill tone={fitTone[fit]} label={label} />
}

export function HoldMeter({ used, holds }: { used: number; holds: number }) {
  const t = useTheme()
  const over = used > holds
  return (
    <View accessibilityLabel={`${used} of ${holds} minutes`} style={{ height: 10, borderRadius: 5, backgroundColor: t.color.line, overflow: 'hidden' }}>
      <View style={{ height: 10, width: `${Math.min(100, holds ? (used / holds) * 100 : 0)}%`, backgroundColor: t.color[over ? 'bad' : 'good'] }} />
    </View>
  )
}

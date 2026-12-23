import { View } from 'react-native'
import { Button, Card, FitPill, HoldMeter, Row, Text } from '../ui/kit.tsx'
import { useTheme, type ThemeName } from '../ui/theme.ts'

export function KitScreen({ name, onTheme }: { name: ThemeName; onTheme: (n: ThemeName) => void }) {
  const t = useTheme()
  return (
    <>
      <Card>
        <Text kind="heading">One set of tokens, two looks</Text>
        <Text tone="muted">Wireframe is for agreeing on the flow. Brand is the visual design. Both restyle every screen.</Text>
        <Row>
          {(['Wireframe', 'Brand'] as const).map((n) => <Button key={n} label={n} variant="secondary" selected={n === name} onPress={() => onTheme(n)} />)}
        </Row>
      </Card>
      <Card>
        <Text kind="heading">Color</Text>
        <Row>
          {Object.entries(t.color).map(([key, value]) => (
            <View key={key} style={{ width: 92, gap: 4 }}>
              <View style={{ height: 40, backgroundColor: value, borderWidth: 1, borderColor: t.color.line, borderRadius: t.radius }} />
              <Text kind="caption">{key}</Text>
              <Text kind="caption" tone="muted">{value}</Text>
            </View>
          ))}
        </Row>
      </Card>
      <Card>
        <Text kind="heading">Type and spacing</Text>
        {Object.entries(t.type).map(([key, size]) => <Text key={key} style={{ fontSize: size }}>{key} {size}</Text>)}
        <Row>
          {Object.entries(t.space).map(([key, size]) => (
            <Row key={key}><View style={{ width: size, height: size, backgroundColor: t.color.accent }} /><Text kind="caption">{key} {size}</Text></Row>
          ))}
        </Row>
      </Card>
      <Card>
        <Text kind="heading">Components</Text>
        <Row>
          <Button label="Primary" onPress={() => {}} />
          <Button label="Secondary" variant="secondary" onPress={() => {}} />
          <Button label="Disabled" disabled onPress={() => {}} />
        </Row>
        <Row><FitPill fit="holds" margin={23} /><FitPill fit="tight" margin={4} /><FitPill fit="too far" margin={-12} /></Row>
        <HoldMeter used={31} holds={45} />
      </Card>
    </>
  )
}

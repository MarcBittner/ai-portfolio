import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import type { Click, Outcome } from "../core/attribution.js";
import { shoppers, type Shopper } from "../core/catalog.js";
import type { Hit, Variant } from "../core/search.js";
import { call } from "./api.js";

type Result = { query: string; variant: Variant; tookMs: number; hits: Hit[] };

export function ShopperScreen({ onLedger, version }: { onLedger: () => void; version: number }) {
  const [query, setQuery] = useState("sneakers");
  const [shopper, setShopper] = useState<Shopper["id"]>("runner");
  const [variant, setVariant] = useState<Variant>("B");
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [visit, setVisit] = useState<{ click: Click; outcome?: Outcome } | null>(null);
  const latest = useRef(0);

  useEffect(() => {
    const mine = ++latest.current;
    const timer = setTimeout(() => {
      call<Result>(`/api/search?q=${encodeURIComponent(query)}&shopper=${shopper}&variant=${variant}`)
        .then((r) => mine === latest.current && (setResult(r), setError("")))
        .catch((e: Error) => mine === latest.current && setError(e.message));
    }, 120);
    return () => clearTimeout(timer);
  }, [query, shopper, variant]);

  useEffect(() => setVisit(null), [version]);

  const open = async (offerId: string) => {
    setVisit({ click: await call<Click>("/api/click", { offerId, variant }) });
    onLedger();
  };
  const buy = async () => {
    if (!visit) return;
    setVisit({ ...visit, outcome: await call<Outcome>("/api/postback", { clickId: visit.click.id }) });
    onLedger();
  };

  return (
    <View style={s.screen}>
      <TextInput accessibilityLabel="Search offers" value={query} onChangeText={setQuery} style={s.input} placeholder="Search offers" />
      <Chips label="Shopper" value={shopper} onPick={setShopper} items={shoppers.map((x) => [x.id, x.name])} />
      <Chips label="Version" value={variant} onPick={setVariant} items={[["A", "A: keyword only"], ["B", "B: hybrid + personal"]]} />
      {error ? <Text style={s.error}>{error}</Text> : null}
      {!result ? <ActivityIndicator /> : <Text style={s.meta}>{result.hits.length} {result.hits.length === 1 ? "offer" : "offers"} · ranked in {result.tookMs.toFixed(1)} ms</Text>}
      {visit ? (
        <View style={s.visit}>
          <Text style={s.title}>At {visit.click.store}: {visit.click.title}</Text>
          <Text style={s.meta}>Tracking id {visit.click.id}, version {visit.click.variant}</Text>
          {visit.outcome ? (
            <Text style={s.good}>{visit.outcome.status === "credited" ? `Order credited. You earn $${visit.outcome.cashback.toFixed(2)} back.` : `Not credited: ${visit.outcome.status}`}</Text>
          ) : (
            <Pressable accessibilityRole="button" style={s.button} onPress={buy}><Text style={s.buttonText}>Complete purchase</Text></Pressable>
          )}
        </View>
      ) : null}
      {result?.hits.length === 0 ? <Text style={s.empty}>No offers match "{result.query}" in version {result.variant}.</Text> : null}
      {result?.hits.map((h) => (
        <View key={h.offer.id} style={s.card}>
          <Text style={s.title}>{h.offer.title}</Text>
          <Text style={s.meta}>{h.offer.store} · ${h.offer.price}</Text>
          {result.variant === "B" ? <Text style={s.cash}>{h.offer.cashbackPct}% back</Text> : null}
          <Text style={s.why}>
            Keyword {h.keyword.toFixed(2)}
            {result.variant === "B" ? ` · meaning ${h.meaning.toFixed(2)}` : ""}
            {h.boost > 0 ? " · boosted for you" : ""}
          </Text>
          <Pressable accessibilityRole="button" style={s.button} onPress={() => open(h.offer.id)}><Text style={s.buttonText}>Go to store</Text></Pressable>
        </View>
      ))}
    </View>
  );
}

function Chips<T extends string>({ label, items, value, onPick }: { label: string; items: Array<[T, string]>; value: T; onPick: (v: T) => void }) {
  return (
    <View style={s.chips} accessibilityLabel={label}>
      {items.map(([id, name]) => (
        <Pressable key={id} accessibilityRole="button" {...{ "aria-pressed": value === id }} onPress={() => onPick(id)} style={[s.chip, value === id && s.chipOn]}>
          <Text style={[s.chipText, value === id && s.chipTextOn]}>{name}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  screen: { gap: 8 },
  input: { borderWidth: 1, borderColor: "#9aa5b1", borderRadius: 10, padding: 10, fontSize: 16, backgroundColor: "#fff" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  chip: { borderWidth: 1, borderColor: "#c3ccd5", borderRadius: 16, paddingVertical: 5, paddingHorizontal: 10, backgroundColor: "#fff" },
  chipOn: { backgroundColor: "#12355b", borderColor: "#12355b" },
  chipText: { fontSize: 13, color: "#12355b" },
  chipTextOn: { color: "#fff" },
  meta: { fontSize: 13, color: "#52606d" },
  card: { backgroundColor: "#fff", borderRadius: 12, borderWidth: 1, borderColor: "#e1e6eb", padding: 10, gap: 3 },
  visit: { backgroundColor: "#eef6ff", borderRadius: 12, borderWidth: 2, borderColor: "#2b6cb0", padding: 10, gap: 4 },
  title: { fontSize: 15, fontWeight: "600", color: "#1f2933" },
  cash: { alignSelf: "flex-start", backgroundColor: "#e3f9e5", color: "#0e5814", fontWeight: "700", paddingHorizontal: 8, borderRadius: 6 },
  why: { fontSize: 12, color: "#7b8794" },
  button: { alignSelf: "flex-start", backgroundColor: "#2b6cb0", borderRadius: 8, paddingVertical: 7, paddingHorizontal: 14, marginTop: 4 },
  buttonText: { color: "#fff", fontWeight: "600" },
  good: { color: "#0e5814", fontWeight: "700" },
  error: { color: "#a61b1b" },
  empty: { padding: 12, color: "#52606d" },
});

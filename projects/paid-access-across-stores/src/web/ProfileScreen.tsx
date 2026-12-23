// Written with React Native primitives; the web build renders it through react-native-web.
import { StyleSheet, Text, View } from "react-native";
import { can, FEATURES, type Entitlement, type Feature } from "../shared/entitlement";

export function ProfileScreen({ customerId, entitlement }: { customerId: string; entitlement: Entitlement }) {
  return (
    <View style={styles.phone}>
      <Text style={styles.small}>In the app</Text>
      <Text style={styles.name}>Customer {customerId}</Text>
      <Text style={[styles.plan, entitlement.plan === "free" && styles.free]}>{entitlement.plan.toUpperCase()}</Text>
      {(Object.keys(FEATURES) as Feature[]).map((f) => (
        <View key={f} style={styles.row}>
          <Text style={styles.label}>{FEATURES[f].label}</Text>
          <Text style={can(entitlement, f) ? styles.on : styles.off}>{can(entitlement, f) ? "Unlocked" : "Locked"}</Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  phone: { borderWidth: 8, borderColor: "#1d2330", borderRadius: 28, padding: 18, gap: 8, backgroundColor: "#fff", width: "100%", maxWidth: 300 },
  small: { fontSize: 12, color: "#667" },
  name: { fontSize: 18, fontWeight: "700" },
  plan: { alignSelf: "flex-start", paddingVertical: 4, paddingHorizontal: 12, borderRadius: 12, backgroundColor: "#d9f2e3", color: "#12603a", fontWeight: "700" },
  free: { backgroundColor: "#fde4e1", color: "#9b2c1f" },
  row: { flexDirection: "row", justifyContent: "space-between", borderTopWidth: 1, borderColor: "#eee", paddingTop: 8 },
  label: { fontSize: 14 },
  on: { fontSize: 14, color: "#12603a", fontWeight: "600" },
  off: { fontSize: 14, color: "#9b2c1f" },
});

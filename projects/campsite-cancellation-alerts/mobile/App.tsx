import { useState } from 'react';
import { SafeAreaView, StyleSheet } from 'react-native';
import { AlertsScreen } from '../shared/AlertsScreen';
import { createClient, newId } from '../shared/api';

const API = process.env.EXPO_PUBLIC_API_URL ?? 'https://campsite-cancellation-alerts-demo.tanglement.dev';

export default function App() {
  const [client] = useState(() => createClient(API, newId()));
  return (
    <SafeAreaView style={styles.root}>
      <AlertsScreen client={client} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({ root: { flex: 1, backgroundColor: '#f6f4ee' } });

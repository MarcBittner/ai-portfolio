import { AppRegistry } from 'react-native';
import App from './App';

const registry = AppRegistry as typeof AppRegistry & {
  runApplication(name: string, params: { rootTag: HTMLElement | null }): void;
};
registry.registerComponent('PurchaseToShares', () => App);
registry.runApplication('PurchaseToShares', { rootTag: document.getElementById('root') });

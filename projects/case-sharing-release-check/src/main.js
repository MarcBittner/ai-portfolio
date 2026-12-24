import { createElement } from 'lwc';
import App from 'c/app';

document.getElementById('root').appendChild(createElement('c-app', { is: App }));

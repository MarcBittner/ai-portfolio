'use strict';
// Loads the Script Includes unchanged, with the one platform global they use.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function load(name) {
  const Class = { create: () => function () { this.initialize.apply(this, arguments); } };
  const context = vm.createContext({ Class });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'servicenow', `${name}.js`), 'utf8'), context);
  return new context[name]();
}

// Values from a vm context carry foreign prototypes; copy them into this one.
const plain = (value) => JSON.parse(JSON.stringify(value));

module.exports = { load, plain };

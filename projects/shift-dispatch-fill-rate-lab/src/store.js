// Document-shaped collections kept in memory (state is rebuilt on start).
export function createStore() {
  const cols = { experiments: [], decisions: [], production: [] };
  let seq = 0;
  return {
    insert(col, doc) {
      const d = { _id: `${col.slice(0, 3)}-${++seq}`, at: new Date().toISOString(), ...doc };
      cols[col].push(d);
      if (cols[col].length > 200) cols[col].shift();
      return d;
    },
    find(col) { return cols[col].slice().reverse(); },
    get(col, id) { return cols[col].find((d) => d._id === id); },
    live() { return cols.production[cols.production.length - 1] || null; },
  };
}

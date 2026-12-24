import { LightningElement, api } from 'lwc';
import { MAX_BYTES, newChangeSet, parseSaves, savesText } from '../../../engine/input';

export default class Workbench extends LightningElement {
  @api release;
  path = '';
  draft;
  savesDraft;
  team = '';
  object = 'Case';
  fileName = '';
  fileText = '';
  uploads = [];
  error = '';
  savesError = '';
  fileError = '';

  @api clear() {
    this.draft = undefined;
    this.savesDraft = undefined;
    this.uploads = [];
    this.error = '';
    this.savesError = '';
    this.fileError = '';
    this.team = '';
    this.fileName = '';
    this.fileText = '';
    const picker = this.template.querySelector('input[type="file"]');
    if (picker) picker.value = '';
  }

  get all() {
    return [
      ...this.release.production.map((f) => ({ set: 'production', team: 'Production', ...f })),
      ...this.release.changeSets.flatMap((c) => c.files.map((f) => ({ set: c.id, team: c.team, ...f }))),
    ].map((f) => ({ ...f, key: `${f.set}|${f.path}` }));
  }

  get current() {
    return this.all.find((f) => f.key === this.path) ?? this.all[0];
  }

  get options() {
    const key = this.current?.key;
    return this.all.map((f) => ({ key: f.key, label: `${f.team}: ${f.path.split('/').pop()}`, selected: f.key === key }));
  }

  get text() {
    return this.draft ?? this.current?.text ?? '';
  }

  get saves() {
    return this.savesDraft ?? savesText(this.release.saves);
  }

  // A textarea has no value attribute, so its content is set as a property.
  get sourceProps() {
    return { value: this.text };
  }

  get savesProps() {
    return { value: this.saves };
  }

  get fileProps() {
    return { value: this.fileText };
  }

  pick(event) {
    this.fileError = '';
    this.path = event.target.value;
    this.draft = undefined;
  }

  edit(event) {
    this.draft = event.target.value;
  }

  saveFile() {
    if (this.text === this.current.text) {
      this.fileError = 'Nothing has changed in this file.';
      return;
    }
    const { set, path } = this.current;
    const text = this.text;
    if (text.length > MAX_BYTES) {
      this.fileError = `That file is too large (limit ${MAX_BYTES / 1000} KB).`;
      return;
    }
    const next = JSON.parse(JSON.stringify(this.release));
    const files = set === 'production' ? next.production : next.changeSets.find((c) => c.id === set).files;
    files.find((f) => f.path === path).text = text;
    const name = path.split('/').pop();
    this.draft = undefined;
    this.fileError = '';
    this.send({
      release: next,
      message: `Re-checked with your edit of ${name}.`,
      edit: { set, title: `${name} was edited by hand here`, consequence: '', preview: '', paths: [path] },
    });
  }

  typed(event) {
    this[event.target.dataset.name] = event.target.value;
  }

  async upload(event) {
    const files = [...event.target.files];
    this.error = '';
    if (files.some((f) => f.size > MAX_BYTES)) {
      this.error = `A file is too large (limit ${MAX_BYTES / 1000} KB).`;
      this.uploads = [];
      return;
    }
    this.uploads = await Promise.all(files.map(async (f) => ({ path: f.name, text: await f.text() })));
  }

  add(event) {
    // The second click of a double click would find the form already empty.
    if (event.detail > 1) return;
    const pasted = this.fileText.trim() ? [{ path: this.fileName, text: this.fileText }] : [];
    try {
      const next = JSON.parse(JSON.stringify(this.release));
      const set = newChangeSet(next, this.team, this.object, [...this.uploads, ...pasted]);
      next.changeSets.push(set);
      this.clear();
      this.send({ release: next, added: set.id, message: `Added the ${set.team} change set to the queue and re-checked.` });
    } catch (e) {
      this.error = e.message;
    }
  }

  editSaves(event) {
    this.savesDraft = event.target.value;
  }

  saveSaves() {
    try {
      const next = JSON.parse(JSON.stringify(this.release));
      next.saves = parseSaves(this.saves, next);
      this.savesDraft = undefined;
      this.savesError = '';
      this.send({ release: next, message: 'Re-checked with your saves.' });
    } catch (e) {
      this.savesError = e.message;
    }
  }

  send(detail) {
    this.error = '';
    this.dispatchEvent(new CustomEvent('changed', { detail }));
  }
}

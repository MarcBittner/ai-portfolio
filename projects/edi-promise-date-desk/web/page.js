/* Draws the page. Everything from a file goes in as text, never as markup. */
(function () {
  'use strict';

  var tickets = [];
  var results = {};
  var owners = {};
  var current = null;
  var openKey = null;
  var tourStep = 0;
  var lastMove = null;

  /* One sentence for the client on why the deciding line matters. */
  var MATTERS = {
    'T1-COUNT': 'A receiver that counts a different number of lines turns the whole file away, so none of these claims start.',
    'T1-CONTROL': 'A receiver that cannot match the opening and closing numbers turns the file away, so none of these claims start.',
    'T1-NUMBER': 'A receiver cannot read this amount, so the file fails before any claim is looked at.',
    'T1-DATE': 'A date that does not exist is turned away, so the claim is not taken in.',
    'T1-CUTOFF': 'Half a file cannot be tested, so none of the claims in it can start.',
    'T2-NPI-MISSING': 'Without the provider number the insurer does not know whom to pay.',
    'T2-NPI-DIGIT': 'A provider number that fails its check digit is turned away, and the hospital is not paid.',
    'T2-DIAGNOSIS': 'A claim without a diagnosis gives the insurer no reason to pay it.',
    'T2-MEMBER': 'Without a member number the insurer cannot tell whose cover should pay.',
    'T2-LENGTH': 'A claim number that is too long cannot be matched when the answer comes back.',
    'T3-TOTAL': 'A claim whose charges do not add up to its total is sent back, so the hospital waits for that money.',
    'T4-PATIENT': 'The insurer cannot tell who was treated, so the claim comes back.',
    'T4-POINTER': 'A charge tied to no diagnosis is refused, so that part of the bill is not paid.',
    'INS-MEMBER-PREFIX': 'The insurer cannot find these patients without its prefix, so the claims come back.',
    'INS-ACCOUNT-LENGTH': 'The insurer would not return the full claim number, so payments could not be matched.',
    'INS-TEST-FLAG': 'A test file marked as live data could be taken for real bills.',
    'INS-APPROVAL': 'The insurer holds a large claim that has no approval number.'
  };

  /* What the places in a claim file are called, said once beside the code. */
  var PLACES = {
    'SE01': 'the number of lines the file says it has',
    'SE02': 'the control number that closes the claim set',
    'GE02': 'the control number that closes the group',
    'IEA02': 'the control number that closes the file',
    'ISA15': 'the mark for test or live data',
    'CLM01': 'the claim number',
    'CLM02': 'the claim total',
    'SV102': 'the charge on one line of a doctor\u2019s claim',
    'SV203': 'the charge on one line of a hospital claim',
    'SV107': 'which diagnosis a charge belongs to',
    'DTP03': 'a date of service',
    'DMG02': 'a birth date',
    'PAT01': 'how the patient is related to the insured',
    'SBR02 and patient level': 'who the insured is, and the block that names the patient',
    'NM109 of the billing provider': 'the provider\u2019s number',
    'NM109 of the insured': 'the member number',
    'HI': 'the diagnoses',
    'REF G1': 'the insurer\u2019s approval number',
    'end of file': 'where the file stops',
    'insurer table': 'a rule of the insurer'
  };

  var KINDS = { professional: 'Doctor\u2019s claims (file type 837P)', institutional: 'Hospital claims (file type 837I)' };
  var TYPES = { 1: 'type 1, the form of the file', 2: 'type 2, what the standard requires', 3: 'type 3, amounts add up',
    4: 'type 4, if this then that', insurer: 'this insurer\u2019s own rule' };

  function byId(id) {
    return document.getElementById(id);
  }

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (name) { node.setAttribute(name, attrs[name]); });
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  }

  function add(parent) {
    Array.prototype.slice.call(arguments, 1).forEach(function (child) { parent.appendChild(child); });
    return parent;
  }

  function work() {
    results = {};
    tickets.forEach(function (t) {
      results[t.key] = EdiChecks.checkFile(t.text, t.rules, { sampleNumbers: true });
    });
    return EdiDesk.plan(tickets, results, owners);
  }

  function ticketOf(key) {
    return tickets.filter(function (t) { return t.key === key; })[0];
  }

  function showPromises() {
    var list = byId('promise-list');
    list.textContent = '';
    tickets.slice().sort(function (a, b) { return a.promised.localeCompare(b.promised); }).forEach(function (t) {
      add(list, add(el('li'), el('span', {}, t.client), el('span', {}, EdiDesk.label(t.promised) + ', ' + t.owner)));
    });
  }

  function stateText(row) {
    if (row.state === 'estimate') {
      return 'Needs a person\u2019s estimate';
    }
    if (row.state === 'late') {
      return 'Late by ' + row.late + (row.late === 1 ? ' working day' : ' working days');
    }
    return 'Holds';
  }

  function decidingLine(row, cause) {
    var file = results[row.key].file;
    var box = el('div', { 'class': 'code' });
    EdiChecks.shownLine(file, cause.first).forEach(function (part, index) {
      if (index) {
        add(box, document.createTextNode(file.element));
      }
      add(box, part.wrong ? el('mark', {}, part.text || '(empty)') : el('span', {}, part.text));
    });
    if (cause.rule === 'T1-CUTOFF') {
      add(box, document.createTextNode(' '), el('mark', {}, '\u2190 the file ends here'));
    }
    return box;
  }

  function causeBlock(row, cause, first) {
    var box = el('div');
    var count = cause.claims ? cause.claims + ' of ' + row.claims + ' claims, 1 cause' : 'the whole file, 1 cause';
    add(box, el('h3', {}, cause.title + ': ' + count));
    add(box, el('p', { 'class': 'quiet' }, (first ? 'The one line of the file that decides' : 'One line that shows it') +
      '. Place: ' + cause.place + ', ' + (PLACES[cause.place] || 'a place in the file') + '. Check ' + TYPES[cause.type] + '.'));
    add(box, decidingLine(row, cause));
    add(box, el('p', {}, 'It says: ' + cause.first.found + '.'));
    add(box, el('p', {}, 'It should say: ' + cause.first.expected + '.'));
    add(box, el('p', {}, MATTERS[cause.rule] || 'A person has to read this finding before a date is given.'));
    add(box, el('p', { 'class': 'quiet' }, cause.owner === 'ours' ? 'Ours to repair, in the mapping (our rules that build the file): ' + cause.hours +
      (cause.hours === 1 ? ' hour' : ' hours') + ', from the table below.' :
      cause.owner === 'sender' ? 'The sender\u2019s: the client needs ' + row.replyDays + ' working days to send it again.' :
        'Not in the table of causes, so no hours and no date are given.'));
    return box;
  }

  function copyBox(title, id, text) {
    var box = el('div');
    var area = el('textarea', { id: id, readonly: 'readonly', rows: String(Math.min(14, text.split('\n').length + 2)), 'aria-label': title });
    area.value = text;
    var button = el('button', { type: 'button' }, 'Copy');
    var said = el('span', { 'class': 'quiet', role: 'status' });
    function byHand() {
      area.select();
      said.textContent = ' Selected. Copy it with your keyboard or menu.';
    }
    button.addEventListener('click', function () {
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(function () { said.textContent = ' Copied. Nothing was sent.'; }, byHand);
      } else {
        byHand();
      }
    });
    return add(box, el('h3', {}, title), area, button, said);
  }

  function picker(row) {
    var label = el('label', { 'class': 'pick' });
    var select = el('select', { id: 'who' });
    EdiDesk.PEOPLE.forEach(function (person) {
      var notes = [];
      if (person.knows.indexOf(row.kind) === -1) {
        notes.push('new to this kind of file');
      }
      if (person.away.length) {
        notes.push('away ' + EdiDesk.label(person.away[0]) + ' to ' + EdiDesk.label(person.away[person.away.length - 1]));
      }
      var option = el('option', { value: person.name }, person.name + (notes.length ? ' (' + notes.join(', ') + ')' : ''));
      option.selected = person.name === row.owner;
      add(select, option);
    });
    select.addEventListener('change', function () { assign(row.key, select.value); });
    return add(label, el('span', {}, 'Who takes this?'), select);
  }

  function openBody(row) {
    var body = el('div', { 'class': 'body' });
    if (row.nobody) {
      add(body, el('p', { 'class': 'nobody' }, 'Nobody on the team can speed this up. The client has to send the file again.'));
    }
    add(body, el('p', {}, KINDS[row.kind] + ' for ' + row.insurer + '. Value of claims waiting: ' +
      EdiChecks.dollars(row.centsPerDay) + ' for each working day.'));
    add(body, el('p', {}, 'The ticket says ' + row.claimedHours + ' hours. The file adds ' + row.repairHours + '.' +
      (row.newKind ? ' ' + row.owner + ' is new to this kind of file, so half as long again: ' + row.hours + ' hours.' : '')));
    add(body, picker(row));
    if (lastMove && lastMove.key === row.key) {
      add(body, el('p', { 'class': 'moved' }, lastMove.text));
    }
    if (!row.causes.length) {
      add(body, el('p', {}, 'The checks found nothing in this file.'));
    }
    row.causes.forEach(function (cause, index) { add(body, causeBlock(row, cause, index === 0)); });
    add(body, copyBox('Note to the client', 'note-client', EdiDesk.clientNote(row)));
    add(body, copyBox('Ticket for the developer', 'note-developer', EdiDesk.developerTicket(row)));
    return body;
  }

  function showRows() {
    var list = byId('rows');
    list.textContent = '';
    current.rows.forEach(function (row) {
      var open = row.key === openKey;
      var item = el('li', { 'class': 'row ' + row.state, 'data-key': row.key });
      var head = el('button', { type: 'button', 'class': 'head', 'aria-expanded': String(open) });
      add(head, add(el('div'), el('span', { 'class': 'name' }, row.client), el('span', { 'class': 'state' }, stateText(row))));
      add(head, add(el('div', { 'class': 'facts' }),
        el('span', {}, 'Promised ' + EdiDesk.label(row.promised)),
        el('span', {}, 'We can keep ' + (row.keep ? EdiDesk.label(row.keep) : 'no date yet')),
        el('span', {}, row.owner + ' does it')));
      add(head, el('div', { 'class': 'reason' }, EdiDesk.reason(row)));
      head.addEventListener('click', function () {
        openKey = open ? null : row.key;
        showRows();
        var again = list.querySelector('[data-key="' + row.key + '"] .head');
        again.focus();
      });
      add(item, head);
      if (open) {
        add(item, openBody(row));
      }
      add(list, item);
    });
  }

  function showTop(moved) {
    var top = byId('top');
    top.textContent = '';
    if (moved) {
      add(top, el('p', { 'class': 'moved' }, moved));
    }
    add(top, el('p', {}, EdiDesk.headline(current)));
  }

  function assign(key, name) {
    var at = byId('who').getBoundingClientRect().top;
    var before = current;
    owners[key] = name;
    current = work();
    var moved = EdiDesk.moved(before, current);
    lastMove = { key: key, text: moved };
    showTop(moved);
    showRows();
    /* The open row may sort elsewhere: keep its menu where the visitor's finger is. */
    window.scrollBy(0, byId('who').getBoundingClientRect().top - at);
    byId('who').focus({ preventScroll: true });
  }

  var TOUR = [
    'The line below is the answer. The top row is open: it shows the one line of the file that moves the date.',
    'In the open row, set "Who takes this?" to Ben. Then read what moved, under the menu: one client is rescued and another is not.',
    'Now set it to Chi, who is new to this kind of file. See who is still late.',
    'Open Fir Ridge Hospital. No choice of person changes its date.'
  ];

  function showTour() {
    var box = byId('tour');
    box.textContent = '';
    box.hidden = tourStep >= TOUR.length;
    if (box.hidden) {
      return;
    }
    add(box, el('p', {}, 'Step ' + (tourStep + 1) + ' of ' + TOUR.length + '. ' + TOUR[tourStep]));
    var last = tourStep === TOUR.length - 1;
    var next = el('button', { type: 'button' }, last ? 'Close the tour' : 'Next step');
    next.addEventListener('click', function () {
      tourStep = last ? TOUR.length : tourStep + 1;
      showTour();
    });
    var buttons = add(el('div'), next);
    if (!last) {
      var skip = el('button', { type: 'button' }, 'Close the tour');
      skip.addEventListener('click', function () { tourStep = TOUR.length; showTour(); });
      add(buttons, skip);
    }
    add(box, buttons);
  }

  function table(head, rows) {
    var t = el('table');
    add(t, add(el('tr'), ...head.map(function (h) { return el('th', {}, h); })));
    rows.forEach(function (r) { add(t, add(el('tr'), ...r.map(function (c) { return el('td', {}, String(c)); }))); });
    return add(el('div', { 'class': 'table' }), t);
  }

  function showHow() {
    var box = byId('how-body');
    box.textContent = '';
    add(box, el('p', {}, 'Rules of this made-up team: each developer works one ticket at a time, earliest promise first, ' +
      'six hours a working day. Monday, January 18 is a holiday. A first file of a kind takes half as long again. ' +
      'Dee is away from Wed Jan 6 to Fri Jan 15. A sender\u2019s wait comes from the client\u2019s own record.'));
    add(box, el('p', {}, 'Checks done: type 1 (the file is well formed), type 2 (what the standard requires), type 3 (amounts ' +
      'add up), type 4 (if this, then that), then the insurer\u2019s own table. Types 5 and 6, code lists and kinds of ' +
      'service, are not done. Made-up provider numbers begin with 9, which real ones never do; a setting for sample data lets them pass.'));
    add(box, table(['Cause', 'Whose', 'Hours'], Object.keys(EdiDesk.CAUSES).map(function (rule) {
      var c = EdiDesk.CAUSES[rule];
      return [c.title, c.owner === 'ours' ? 'our mapping' : 'the sender', c.owner === 'ours' ? c.hours : 'their reply time'];
    })));
  }

  function run() {
    owners = {};
    lastMove = null;
    current = work();
    openKey = current.rows[0].key;
    tourStep = 0;
    byId('promises').hidden = true;
    byId('results').hidden = false;
    byId('run').hidden = true;
    showTour();
    showTop('');
    showRows();
    showHow();
  }

  function reset() {
    owners = {};
    openKey = null;
    current = null;
    byId('results').hidden = true;
    byId('promises').hidden = false;
    byId('run').hidden = false;
    byId('how').open = false;
    window.scrollTo(0, 0);
  }

  byId('run').addEventListener('click', run);
  byId('reset').addEventListener('click', reset);

  fetch('/api/tickets').then(function (response) {
    if (!response.ok) {
      throw new Error('status ' + response.status);
    }
    return response.json();
  }).then(function (data) {
    tickets = data;
    showPromises();
    byId('run').disabled = false;
  }).catch(function () {
    var problem = byId('problem');
    problem.hidden = false;
    problem.textContent = 'The tickets could not be loaded, so the button is off. Reload the page to try again.';
  });
}());

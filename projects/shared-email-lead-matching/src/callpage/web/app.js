(function () {
  var $ = function (id) { return document.getElementById(id); };
  var data = null;
  var week2 = null;
  var previous = null;
  
  function el(tag, text, cls) {
    var node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }

  function get(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ' answered ' + r.status);
      return url.indexOf('/code/') === 0 ? r.text() : r.json();
    });
  }

  var loaded = get('/results.json').then(function (d) {
    data = d;
    $('count').textContent = d.requests;
    return get('/results-week2.json').then(function (w) { week2 = w; }, function () { week2 = null; });
  });

  function card(r) {
    var box = el('div', undefined, 'card');
    box.appendChild(el('b', r.name));
    [r.day, r.email, r.phone, r.street, 'Watch is for: ' + (r.wearer || 'the person asking')].forEach(function (line) {
      box.appendChild(el('div', line));
    });
    return box;
  }

  function item(entry) {
    var box = el('article', undefined, 'item');
    box.appendChild(el('h3', entry.title));
    box.appendChild(el('p', entry.text));
    var pair = el('div', undefined, 'pair');
    pair.appendChild(card(entry.a));
    pair.appendChild(card(entry.b));
    box.appendChild(pair);
    return box;
  }

  function list(target, entries, empty) {
    target.textContent = '';
    if (!entries.length) {
      target.appendChild(el('p', empty));
      return;
    }
    entries.slice(0, 3).forEach(function (e) { target.appendChild(item(e)); });
    if (entries.length > 3) {
      var more = el('details');
      more.appendChild(el('summary', 'Show the other ' + (entries.length - 3)));
      entries.slice(3).forEach(function (e) { more.appendChild(item(e)); });
      target.appendChild(more);
    }
  }

  function figures(s) {
    return s.people + ' people need a call. ' + s.one + ' get one call, ' + s.none + ' get none, ' + s.two + ' get two.';
  }

  function pairs(n) {
    if (n === 0) return 'No pair goes to a colleague.';
    return n + (n === 1 ? ' pair goes' : ' pairs go') + ' to a colleague.';
  }

  function label(rule) {
    var option = $('rule').querySelector('option[value="' + rule + '"]');
    return option.getAttribute('data-full') || option.textContent;
  }

  function show() {
    var rule = $('rule').value;
    var s = data.rules[rule];
    var date = new Date(data.run_date + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
    $('source').textContent = 'Saved run of the WordPress plugin, ' + date + ', WordPress ' + data.wordpress + '.';
    $('before').hidden = !previous;
    if (previous) {
      $('before').textContent = 'Before: ' + previous.none + ' get none, ' + previous.two + ' get two, ' + previous.colleague + ' to a colleague (' + previous.label + ').';
    }
    $('result').hidden = false;
    $('sentence').textContent = figures(s);
    $('colleague-count').textContent = pairs(s.colleague);
    $('chosen').textContent = 'Same person when ' + label(rule) + '. A person means the one the call is about: a daughter who asks for both parents counts as two.';
    list($('none'), s.none_list, 'Nobody is left without a call in this week.');
    list($('two'), s.two_list, 'Nobody is called twice.');
    list($('colleague'), s.colleague_list, 'This rule never asks a colleague. It always decides by itself.');

    var better = rule === 'name' ? data.better_elsewhere : [];
    $('better-box').hidden = !better.length;
    $('better').textContent = '';
    better.forEach(function (b) {
      var names = b.rules.map(function (r) { return '"' + label(r) + '"'; }).join(' or ');
      $('better').appendChild(el('li', b.name + ' gets one call, not two, when the rule is ' + names + '.'));
    });

    $('week2').hidden = !week2;
    if (week2) {
      var w = week2.rules[rule];
      $('week2').textContent = 'A second made-up week with other names, run once afterwards, same rule: ' + figures(w) + ' ' + pairs(w.colleague);
    }
    var d = s.delivery;
    $('delivery').textContent = 'In this run the button was pressed ' + d.presses + ' times for ' + d.stored + ' requests. The stand-in lost ' + d.answers_lost
      + ' answers, was busy ' + d.busy + ' times and over its limit ' + d.over_limit + ' times, and the sending was cut off once halfway. The customer list holds '
      + d.in_list + ' of ' + d.stored + ' requests, each once.';

    $('rules').textContent = '';
    Object.keys(data.rules).forEach(function (key) {
      var r = data.rules[key];
      var row = el('tr', undefined, key === rule ? 'current' : '');
      var head = el('th', label(key));
      head.scope = 'row';
      row.appendChild(head);
      [r.none, r.two, r.colleague].forEach(function (n) { row.appendChild(el('td', String(n))); });
      $('rules').appendChild(row);
    });
    previous = { none: s.none, two: s.two, colleague: s.colleague, label: label(rule) };
  }

  function run() {
    return loaded.then(show).catch(function () {
      $('problem').hidden = false;
      $('problem').textContent = 'The saved results could not be loaded. Please reload the page.';
    });
  }

  $('ask').addEventListener('submit', function (event) {
    event.preventDefault();
    run();
  });

  $('reset').addEventListener('click', function () {
    previous = null;
    $('rule').value = 'email';
    $('result').hidden = true;
    $('code').open = false;
    closeTour();
    window.scrollTo(0, 0);
    $('show').focus();
  });

  $('code').addEventListener('toggle', function () {
    if (!$('code').open) return;
    ['matcher', 'sender'].forEach(function (name) {
      get('/code/' + name).then(function (t) { $(name).textContent = t; }, function () { $(name).textContent = 'Could not be loaded.'; });
    });
  });

  var steps = [
    { text: '1 of 4. The menu starts on the simplest rule: same email, same person. Run it.', next: 'Show who gets a call', mark: 'ask',
      act: function () { $('rule').value = 'email'; previous = null; return run(); } },
    { text: '2 of 4. Under "Nobody calls them", one partner\'s request was written over the other\'s. Now try the name rule.', next: 'Use the name rule', mark: 'none',
      act: function () { $('rule').value = 'name'; return run(); } },
    { text: '3 of 4. The line "Before" shows what changed. Some pairs cannot be told apart.', next: 'See the unclear ones', mark: 'before',
      act: function () { $('colleague-head').scrollIntoView(); } },
    { text: '4 of 4. Unclear pairs stay as two entries for a person to check. "Reset sample data" at the bottom starts over.', next: 'Close the tour', mark: 'colleague' }
  ];
  var step = -1;

  function unmark() {
    document.querySelectorAll('.highlight').forEach(function (n) { n.classList.remove('highlight'); });
  }

  function closeTour() {
    unmark();
    step = -1;
    $('tour').hidden = true;
  }

  function showStep(n) {
    unmark();
    step = n;
    $('tour').hidden = false;
    $('tour-text').textContent = steps[n].text;
    $('tour-next').textContent = steps[n].next;
    $(steps[n].mark).classList.add('highlight');
    if (n < 3) $(steps[n].mark).scrollIntoView({ block: n === 1 ? 'start' : 'center' });
  }

  $('tour-start').addEventListener('click', function (event) {
    event.preventDefault();
    showStep(0);
    $('tour-next').focus();
  });

  $('tour-next').addEventListener('click', function () {
    var current = steps[step];
    if (step === steps.length - 1) {
      closeTour();
      return;
    }
    Promise.resolve(current.act()).then(function () { showStep(step + 1); });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeTour();
  });
})();

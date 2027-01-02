/* From findings to causes, from causes to dates. Same input, same answer: nothing here searches for a best plan. */
var EdiDesk = (function () {
  'use strict';

  var TODAY = '2027-01-04';
  var HOLIDAYS = ['2027-01-18'];
  var HOURS_PER_DAY = 6;
  var NEW_KIND_FACTOR = 1.5;

  /* The four developers of this made-up team. */
  var PEOPLE = [
    { name: 'Ana', knows: ['professional', 'institutional'], away: [] },
    { name: 'Ben', knows: ['professional', 'institutional'], away: [] },
    { name: 'Chi', knows: ['professional'], away: [] },
    { name: 'Dee', knows: ['professional', 'institutional'],
      away: ['2027-01-06', '2027-01-07', '2027-01-08', '2027-01-11', '2027-01-12', '2027-01-13', '2027-01-14', '2027-01-15'] }
  ];

  /* The table of causes. "ours" is a mapping repair and costs hours. "sender" is content only the
     client can send, and costs their reply time. A rule missing here is never guessed. */
  var CAUSES = {
    'T1-COUNT': { owner: 'ours', hours: 1, title: 'The count of lines at the end of the file is wrong' },
    'T1-CONTROL': { owner: 'ours', hours: 1, title: 'Two control numbers that must match do not' },
    'T1-NUMBER': { owner: 'ours', hours: 2, title: 'An amount is not a number' },
    'T1-DATE': { owner: 'ours', hours: 2, title: 'A date does not exist' },
    'T1-CUTOFF': { owner: 'sender', hours: 0, title: 'The file stops half way' },
    'T2-NPI-MISSING': { owner: 'sender', hours: 0, title: 'The provider number is missing' },
    'T2-NPI-DIGIT': { owner: 'sender', hours: 0, title: 'The provider number is not a valid number' },
    'T2-DIAGNOSIS': { owner: 'sender', hours: 0, title: 'Claims carry no diagnosis' },
    'T2-MEMBER': { owner: 'sender', hours: 0, title: 'The member number is missing' },
    'T2-LENGTH': { owner: 'ours', hours: 2, title: 'A claim number is longer than the standard allows' },
    'T3-TOTAL': { owner: 'ours', hours: 5, title: 'The charges do not add up to the claim total' },
    'T4-PATIENT': { owner: 'ours', hours: 4, title: 'The patient is not the insured person and is not named' },
    'T4-POINTER': { owner: 'ours', hours: 2, title: 'A charge points to a diagnosis the claim does not have' },
    'INS-MEMBER-PREFIX': { owner: 'ours', hours: 3, title: 'Member numbers lack the insurer\u2019s prefix' },
    'INS-ACCOUNT-LENGTH': { owner: 'ours', hours: 2, title: 'Claim numbers are too long for this insurer' },
    'INS-TEST-FLAG': { owner: 'ours', hours: 1, title: 'The test file is marked as live data' },
    'INS-APPROVAL': { owner: 'sender', hours: 0, title: 'Large claims carry no approval number' }
  };

  var NUMBERS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten'];
  var DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function asDate(iso) {
    return new Date(iso + 'T00:00:00Z');
  }

  function label(iso) {
    var d = asDate(iso);
    return DAYS[d.getUTCDay()] + ' ' + MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate();
  }

  function nextDay(iso) {
    var d = asDate(iso);
    d.setUTCDate(d.getUTCDate() + 1);
    return d.toISOString().slice(0, 10);
  }

  function working(iso, away) {
    var day = asDate(iso).getUTCDay();
    return day !== 0 && day !== 6 && HOLIDAYS.indexOf(iso) === -1 && (!away || away.indexOf(iso) === -1);
  }

  function afterWorkingDays(from, count) {
    var day = from;
    var left = count;
    while (left > 0) {
      day = nextDay(day);
      if (working(day)) {
        left -= 1;
      }
    }
    return day;
  }

  function daysLate(promised, keep) {
    var day = promised;
    var late = 0;
    while (day < keep) {
      day = nextDay(day);
      if (working(day)) {
        late += 1;
      }
    }
    return late;
  }

  function personByName(name) {
    return PEOPLE.filter(function (p) { return p.name === name; })[0];
  }

  function read(ticket, result, owner) {
    var person = personByName(owner);
    var row = {
      key: ticket.key, client: ticket.client, insurer: ticket.insurer, kind: ticket.kind, promised: ticket.promised,
      centsPerDay: ticket.centsPerDay, replyDays: ticket.replyDays, owner: owner, claimedHours: ticket.hours,
      claims: result.claims, causes: [], repairHours: 0, waitDays: 0, unknown: false,
      newKind: person.knows.indexOf(ticket.kind) === -1
    };
    result.causes.forEach(function (cause) {
      var entry = CAUSES[cause.rule];
      row.causes.push({
        rule: cause.rule, type: cause.type, place: cause.place, claims: cause.claims.length, first: cause.first,
        owner: entry ? entry.owner : 'unknown', hours: entry ? entry.hours : null,
        title: entry ? entry.title : 'A finding the table of causes does not know'
      });
      if (!entry) {
        row.unknown = true;
      } else if (entry.owner === 'sender') {
        row.waitDays = Math.max(row.waitDays, ticket.replyDays);
      } else {
        row.repairHours += entry.hours;
      }
    });
    /* The cause that decides stands first: the sender's, since no hour shortens it. */
    row.causes.sort(function (a, b) { return rank(a) - rank(b); });
    row.hours = (ticket.hours + row.repairHours) * (row.newKind ? NEW_KIND_FACTOR : 1);
    return row;
  }

  function rank(cause) {
    return cause.owner === 'unknown' ? 0 : cause.owner === 'sender' ? 1 : 2;
  }

  /* One ticket at a time, earliest promise first, then the larger value waiting. */
  function queueOrder(a, b) {
    return a.promised.localeCompare(b.promised) || b.centsPerDay - a.centsPerDay || a.client.localeCompare(b.client);
  }

  function schedule(rows) {
    PEOPLE.forEach(function (person) {
      var day = TODAY;
      var used = 0;
      rows.filter(function (r) { return r.owner === person.name; }).sort(queueOrder).forEach(function (r) {
        var left = r.hours;
        var finished = day;
        while (left > 0) {
          if (!working(day, person.away) || used >= HOURS_PER_DAY) {
            day = nextDay(day);
            used = 0;
          } else {
            var take = Math.min(left, HOURS_PER_DAY - used);
            used += take;
            left -= take;
            finished = day;
          }
        }
        r.devDone = finished;
      });
    });
  }

  function plan(tickets, results, owners) {
    var rows = tickets.map(function (t) { return read(t, results[t.key], owners[t.key] || t.owner); });
    schedule(rows);
    rows.forEach(function (r) {
      var arrival = r.waitDays ? afterWorkingDays(TODAY, r.waitDays) : TODAY;
      r.arrival = r.waitDays ? arrival : null;
      r.keep = r.unknown ? null : (arrival > r.devDone ? arrival : r.devDone);
      r.late = r.keep ? daysLate(r.promised, r.keep) : 0;
      r.state = r.unknown ? 'estimate' : r.late ? 'late' : 'holds';
      /* True when the sender alone already misses the date. */
      r.nobody = !!r.waitDays && arrival > r.promised;
    });
    rows.sort(function (a, b) {
      return stateRank(a) - stateRank(b) || b.late * b.centsPerDay - a.late * a.centsPerDay || queueOrder(a, b);
    });
    return { rows: rows };
  }

  function stateRank(r) {
    return r.state === 'estimate' ? 0 : r.state === 'late' ? 1 : 2;
  }

  function word(count) {
    return NUMBERS[count] || String(count);
  }

  function headline(p) {
    var total = p.rows.length;
    var bad = p.rows.filter(function (r) { return r.state !== 'holds'; });
    if (!bad.length) {
      return 'All ' + word(total).toLowerCase() + ' dates hold.';
    }
    var holds = total - bad.length;
    return word(holds) + ' of ' + word(total).toLowerCase() + ' dates ' + (holds === 1 ? 'holds' : 'hold') + '. ' +
      word(bad.length) + (bad.length === 1 ? ' does' : ' do') + ' not: call ' + bad[0].client + ' today.';
  }

  function span(count) {
    return word(count).toLowerCase() + (count === 1 ? ' day' : ' days');
  }

  /* What one change moved, in the order of the new list. */
  function moved(before, after) {
    var old = {};
    before.rows.forEach(function (r) { old[r.key] = r; });
    var good = [];
    var other = [];
    after.rows.forEach(function (r) {
      var was = old[r.key];
      if (was.state !== 'holds' && r.state === 'holds') {
        good.push(r.client + ' now holds.');
      } else if (r.state === 'late' && was.state !== 'estimate' && r.late > was.late) {
        other.push(r.client + ' slips by ' + span(r.late - was.late) + (was.late ? ' more.' : '.'));
      } else if (r.state === 'late' && r.late < was.late) {
        other.push(r.client + ' gains ' + span(was.late - r.late) + ' and is still late.');
      }
    });
    var said = good.concat(other);
    return said.length ? said.join(' ') : 'No date that was promised changes.';
  }

  function claimsText(count) {
    return count === 1 ? '1 claim' : count + ' claims';
  }

  function reason(row) {
    if (!row.causes.length) {
      if (row.state === 'holds') {
        return 'The file agrees with the ticket: ' + row.claimedHours + ' hours of work left.';
      }
      return 'The file is clean. ' + row.owner + ' does not reach ' + row.hours + ' hours of work in time.';
    }
    var text = row.causes.map(function (c) {
      var who = c.claims ? c.title + ' (' + claimsText(c.claims) + ')' : c.title;
      if (c.owner === 'sender') {
        return who + '; the client has to send it again, ' + row.waitDays + ' working days';
      }
      if (c.owner === 'unknown') {
        return who + '; needs a person\u2019s estimate';
      }
      return who + '; one mapping fix, ' + c.hours + (c.hours === 1 ? ' hour' : ' hours');
    }).join('. ');
    return text + '.';
  }

  /* Fixed sentences, no model. The client reads only what concerns them. */
  var CONCERNS = {
    'T1-COUNT': 'our test file fails its own segment count, which we are correcting',
    'T1-CONTROL': 'our test file has two control numbers that disagree, which we are correcting',
    'T1-NUMBER': 'an amount in our test file is not readable, which we are correcting',
    'T1-DATE': 'a date in our test file does not exist, which we are correcting',
    'T1-CUTOFF': 'the file we received from you stops half way',
    'T2-NPI-MISSING': 'your file carries no provider number',
    'T2-NPI-DIGIT': 'the provider number in your file is not a valid number',
    'T2-DIAGNOSIS': 'claims in your file carry no diagnosis',
    'T2-MEMBER': 'claims in your file carry no member number',
    'T2-LENGTH': 'claim numbers in our test file are too long, which we are correcting',
    'T3-TOTAL': 'in our test file the charges do not add up to the claim totals, which we are correcting',
    'T4-PATIENT': 'our test file does not name patients who are not the insured, which we are correcting',
    'T4-POINTER': 'our test file links charges to diagnoses that are not there, which we are correcting',
    'INS-MEMBER-PREFIX': 'our test file writes member numbers without your insurer\u2019s prefix, which we are correcting',
    'INS-ACCOUNT-LENGTH': 'claim numbers in our test file are too long for your insurer, which we are correcting',
    'INS-TEST-FLAG': 'our test file was marked as live data, which we are correcting',
    'INS-APPROVAL': 'large claims in your file carry no approval number'
  };

  function clientNote(row) {
    var lines = ['To ' + row.client + ': your claim file for ' + row.insurer + '.'];
    if (row.state === 'holds') {
      lines.push('The date of ' + label(row.promised) + ' stands.');
    } else if (row.state === 'late') {
      lines.push('We promised ' + label(row.promised) + '. The date we can keep is ' + label(row.keep) + '.');
    } else {
      lines.push('We promised ' + label(row.promised) + '. We cannot confirm it yet and will come back with a date.');
    }
    var why = row.causes.map(function (c) { return CONCERNS[c.rule] || 'a finding in the file needs a closer look'; });
    if (why.length) {
      lines.push('Why: ' + why.join('; ') + '.');
    } else if (row.state !== 'holds') {
      lines.push('Why: the work before your date is more than we planned.');
    }
    if (row.waitDays) {
      lines.push('What we need from you: send the complete, corrected file by ' + label(row.arrival) + '.');
    } else {
      lines.push('What we need from you: nothing today.');
    }
    return lines.join('\n');
  }

  function developerTicket(row) {
    var lines = [row.client + ', ' + row.insurer + ', ' + (row.kind === 'institutional' ? 'hospital' : 'doctor\u2019s') + ' claims. Assigned to ' + row.owner + '.'];
    lines.push('Due: ' + (row.keep ? label(row.keep) : 'needs a person\u2019s estimate') + ' (promised ' + label(row.promised) + ').');
    if (!row.causes.length) {
      lines.push('The checks found nothing in the test file. Finish the ' + row.claimedHours + ' hours on the ticket.');
    }
    row.causes.forEach(function (c, index) {
      lines.push('');
      lines.push('Cause ' + (index + 1) + ': ' + c.title + '.');
      lines.push('Place: ' + c.place + (c.claims ? ', ' + claimsText(c.claims) : ', whole file') + '.');
      lines.push('Found: ' + c.first.found + '.');
      lines.push('Expected: ' + c.first.expected + '.');
      lines.push('Insurer rule: ' + (c.type === 'insurer' ? c.first.expected + ' (rule of ' + row.insurer + ')' : 'none, this is the standard') + '.');
      lines.push(c.owner === 'sender' ? 'Owner: the sender. Ask for a new file, no mapping change.' : 'Owner: our mapping.');
      lines.push('Test that must pass: on a new test file, the check "' + c.title + '" reports nothing.');
    });
    return lines.join('\n');
  }

  return {
    TODAY: TODAY,
    HOLIDAYS: HOLIDAYS,
    PEOPLE: PEOPLE,
    CAUSES: CAUSES,
    plan: plan,
    headline: headline,
    moved: moved,
    reason: reason,
    label: label,
    clientNote: clientNote,
    developerTicket: developerTicket
  };
}());

if (typeof module !== 'undefined') {
  module.exports = EdiDesk;
}

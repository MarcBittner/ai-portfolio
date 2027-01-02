/* Reader and checks for made-up 837 claim files. Plain old-style functions, no imports and no build
   step, the shape of a shared code template. The same file runs in the browser and under Node. */
var EdiChecks = (function () {
  'use strict';

  var CLAIM_NUMBER_MAX = 38;

  /* The separators are stated by the file itself, in its fixed-length first segment. */
  function readFile(text) {
    if (typeof text !== 'string' || text.length < 106 || text.slice(0, 3) !== 'ISA') {
      return null;
    }
    var element = text.charAt(3);
    var component = text.charAt(104);
    var terminator = text.charAt(105);
    var parts = text.split(terminator);
    var tail = parts.pop().replace(/^[\r\n]+|[\r\n]+$/g, '');
    var segments = [];
    var i;
    for (i = 0; i < parts.length; i += 1) {
      var raw = parts[i].replace(/^[\r\n]+/, '');
      if (raw.length) {
        segments.push(raw.split(element));
      }
    }
    /* Text after the last terminator means the file stopped in the middle of a segment. */
    if (tail.length) {
      segments.push(tail.split(element));
    }
    var last = segments[segments.length - 1];
    return {
      element: element,
      component: component,
      terminator: terminator,
      segments: segments,
      complete: !tail.length && !!last && last[0] === 'IEA'
    };
  }

  function value(segment, index) {
    return segment[index] === undefined ? '' : segment[index];
  }

  /* Money is whole cents. Anything that is not a plain number gives null. */
  function cents(text) {
    var match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(text);
    if (!match) {
      return null;
    }
    var part = match[3] || '';
    while (part.length < 2) {
      part += '0';
    }
    var amount = Number(match[2]) * 100 + Number(part);
    return match[1] ? -amount : amount;
  }

  function dollars(amount) {
    var sign = amount < 0 ? '-' : '';
    var abs = Math.abs(amount);
    var whole = String(Math.floor(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    var part = abs % 100;
    return sign + '$' + whole + '.' + (part < 10 ? '0' : '') + part;
  }

  function realDate(text) {
    var match = /^(\d{4})(\d{2})(\d{2})$/.exec(text);
    if (!match) {
      return false;
    }
    var year = Number(match[1]);
    var month = Number(match[2]);
    var day = Number(match[3]);
    var date = new Date(Date.UTC(year, month - 1, day));
    return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
  }

  /* Check digit of a provider number: Luhn as if 80840 stood in front, which adds a constant 24.
     Numbers beginning with 9 are let through only for sample data: real ones begin with 1 or 2. */
  function providerNumberOk(number, sampleNumbers) {
    if (!/^\d{10}$/.test(number)) {
      return false;
    }
    var first = number.charAt(0);
    if (first !== '1' && first !== '2' && !(sampleNumbers && first === '9')) {
      return false;
    }
    var total = 24;
    var i;
    for (i = 0; i < 9; i += 1) {
      var digit = Number(number.charAt(i)) * (i % 2 === 0 ? 2 : 1);
      total += digit > 9 ? digit - 9 : digit;
    }
    return (10 - (total % 10)) % 10 === Number(number.charAt(9));
  }

  function typeOf(rule) {
    return rule.charAt(0) === 'T' ? Number(rule.charAt(1)) : 'insurer';
  }

  function checkFile(text, insurerRules, settings) {
    var file = readFile(text);
    var findings = [];
    var claims = [];
    var options = settings || {};

    function note(rule, place, claim, at, element, found, expected) {
      findings.push({ rule: rule, place: place, claim: claim, at: at, element: element, found: found, expected: expected });
    }

    if (!file) {
      note('T1-CONTROL', 'ISA', null, 0, 0, 'no readable first segment', 'a file that begins with ISA');
      return result(file, findings, claims);
    }
    var segments = file.segments;
    /* Half a file says nothing reliable about its claims, so nothing else is read from it. */
    if (!file.complete) {
      note('T1-CUTOFF', 'end of file', null, segments.length - 1, 0,
        'the file stops in the middle', 'closing segments SE, GE and IEA');
      return result(file, findings, claims);
    }

    var isa = segments[0];
    var gs = null;
    var st = null;
    var stAt = 0;
    var subscriber = null;
    var claim = null;
    var i;

    function closeLevel() {
      if (subscriber && subscriber.notSelf && !subscriber.patient) {
        note('T4-PATIENT', 'SBR02 and patient level', subscriber.claim || 'level ' + subscriber.id, subscriber.at, 2,
          'the patient is not the insured person, and no patient level follows', 'a patient level with name and relation');
      }
      subscriber = null;
    }

    function closeClaim() {
      if (!claim) {
        return;
      }
      if (!claim.diagnoses) {
        note('T2-DIAGNOSIS', 'HI', claim.number, claim.at, 0, 'no diagnosis on the claim', 'at least one diagnosis (HI)');
      }
      var sum = 0;
      var readable = claim.total !== null;
      var j;
      for (j = 0; j < claim.lines.length; j += 1) {
        var line = claim.lines[j];
        if (line.amount === null) {
          readable = false;
        } else {
          sum += line.amount;
        }
        if (claim.diagnoses) {
          var pointers = line.pointers.length ? line.pointers.split(file.component) : [];
          var k;
          for (k = 0; k < pointers.length; k += 1) {
            if (!/^\d+$/.test(pointers[k]) || Number(pointers[k]) < 1 || Number(pointers[k]) > claim.diagnoses) {
              note('T4-POINTER', 'SV107', claim.number, line.at, 7, 'a service line points to diagnosis ' + pointers[k] +
                ', the claim has ' + claim.diagnoses, claim.diagnoses === 1 ? 'a pointer to diagnosis 1' : 'a pointer from 1 to ' + claim.diagnoses);
              break;
            }
          }
        }
      }
      if (readable && sum !== claim.total) {
        note('T3-TOTAL', 'CLM02', claim.number, claim.at, 2, 'claim total ' + dollars(claim.total),
          dollars(sum) + ', the sum of its service lines');
      }
      claims.push(claim);
      applyInsurer(claim);
      claim = null;
    }

    function applyInsurer(done) {
      var j;
      for (j = 0; j < insurerRules.length; j += 1) {
        var rule = insurerRules[j];
        if (rule.kind === 'INS-MEMBER-PREFIX' && done.member && done.member.indexOf(rule.value) !== 0) {
          note(rule.kind, 'NM109 of the insured', done.number, done.memberAt, 9,
            'a member number without the prefix ' + rule.value, 'a member number that starts with ' + rule.value);
        } else if (rule.kind === 'INS-ACCOUNT-LENGTH' && done.number.length > rule.value) {
          note(rule.kind, 'CLM01', done.number, done.at, 1, 'a claim number of ' + done.number.length + ' characters',
            'at most ' + rule.value + ' characters');
        } else if (rule.kind === 'INS-APPROVAL' && done.total !== null && done.total > rule.value && !done.approval) {
          note(rule.kind, 'REF G1', done.number, done.at, 2, 'no approval number on a claim of ' + dollars(done.total),
            'an approval number (REF G1) above ' + dollars(rule.value));
        } else if (rule.kind !== 'INS-MEMBER-PREFIX' && rule.kind !== 'INS-ACCOUNT-LENGTH' &&
                   rule.kind !== 'INS-APPROVAL' && rule.kind !== 'INS-TEST-FLAG') {
          /* A rule nobody wrote a check for is reported, never passed in silence. */
          note(rule.kind, 'insurer table', done.number, done.at, 0, 'a rule this page cannot check', 'a person reads it');
        }
      }
    }

    var j;
    for (j = 0; j < insurerRules.length; j += 1) {
      if (insurerRules[j].kind === 'INS-TEST-FLAG' && value(isa, 15) !== insurerRules[j].value) {
        note('INS-TEST-FLAG', 'ISA15', null, 0, 15, 'marked ' + value(isa, 15) + ', which means live data',
          'marked ' + insurerRules[j].value + ', test data');
      }
    }

    for (i = 0; i < segments.length; i += 1) {
      var s = segments[i];
      var tag = s[0];
      if (tag === 'GS') {
        gs = s;
      } else if (tag === 'ST') {
        st = s;
        stAt = i;
      } else if (tag === 'SE') {
        closeClaim();
        closeLevel();
        var counted = i - stAt + 1;
        if (value(s, 1) !== String(counted)) {
          note('T1-COUNT', 'SE01', null, i, 1, 'says ' + value(s, 1) + ' segments', String(counted) + ', counted from ST to SE');
        }
        if (!st || value(s, 2) !== value(st, 2)) {
          note('T1-CONTROL', 'SE02', null, i, 2, 'control number ' + value(s, 2), value(st || [], 2) + ', as in ST02');
        }
      } else if (tag === 'GE') {
        if (!gs || value(s, 2) !== value(gs, 6)) {
          note('T1-CONTROL', 'GE02', null, i, 2, 'control number ' + value(s, 2), value(gs || [], 6) + ', as in GS06');
        }
      } else if (tag === 'IEA') {
        if (value(s, 2) !== value(isa, 13)) {
          note('T1-CONTROL', 'IEA02', null, i, 2, 'control number ' + value(s, 2), value(isa, 13) + ', as in ISA13');
        }
      } else if (tag === 'HL') {
        closeClaim();
        if (value(s, 3) === '22') {
          closeLevel();
          subscriber = { id: value(s, 1), at: i, notSelf: false, patient: false, member: '', memberAt: i, claim: null };
        } else if (value(s, 3) === '23' && subscriber && value(s, 2) === subscriber.id) {
          subscriber.patient = true;
        }
      } else if (tag === 'SBR' && subscriber) {
        subscriber.notSelf = value(s, 2) !== '18';
        subscriber.at = i;
      } else if (tag === 'PAT' && !value(s, 1)) {
        note('T4-PATIENT', 'PAT01', subscriber ? subscriber.id : null, i, 1, 'no relation to the insured',
          'the relation of the patient to the insured');
      } else if (tag === 'NM1' && value(s, 1) === '85') {
        if (!value(s, 9)) {
          note('T2-NPI-MISSING', 'NM109 of the billing provider', null, i, 9, 'no provider number', 'a ten digit provider number');
        } else if (!providerNumberOk(value(s, 9), options.sampleNumbers)) {
          note('T2-NPI-DIGIT', 'NM109 of the billing provider', null, i, 9, 'a number whose check digit is wrong',
            'a provider number with a correct check digit');
        }
      } else if (tag === 'NM1' && value(s, 1) === 'IL' && subscriber) {
        subscriber.member = value(s, 9);
        subscriber.memberAt = i;
        if (!value(s, 9)) {
          note('T2-MEMBER', 'NM109 of the insured', 'level ' + subscriber.id, i, 9, 'no member number',
            'the member number of the insured');
        }
      } else if (tag === 'DMG') {
        if (!realDate(value(s, 2))) {
          note('T1-DATE', 'DMG02', subscriber ? 'level ' + subscriber.id : null, i, 2, 'a birth date that does not exist',
            'a real date');
        }
      } else if (tag === 'DTP') {
        var dates = value(s, 2) === 'RD8' ? value(s, 3).split('-') : [value(s, 3)];
        var bad = dates.filter(function (d) { return !realDate(d); });
        if (bad.length) {
          note('T1-DATE', 'DTP03', claim ? claim.number : null, i, 3, bad[0] + ', a date that does not exist', 'a real date');
        }
      } else if (tag === 'CLM') {
        closeClaim();
        claim = {
          number: value(s, 1), at: i, total: cents(value(s, 2)), lines: [], diagnoses: 0, approval: false,
          member: subscriber ? subscriber.member : '', memberAt: subscriber ? subscriber.memberAt : i
        };
        if (subscriber) {
          subscriber.claim = claim.number;
        }
        if (claim.total === null) {
          note('T1-NUMBER', 'CLM02', claim.number, i, 2, value(s, 2) + ', which is not a number', 'a number');
        }
        if (claim.number.length > CLAIM_NUMBER_MAX) {
          note('T2-LENGTH', 'CLM01', claim.number, i, 1, claim.number.length + ' characters', 'at most ' + CLAIM_NUMBER_MAX);
        }
      } else if (tag === 'HI' && claim) {
        claim.diagnoses = s.length - 1;
      } else if (tag === 'REF' && value(s, 1) === 'G1' && claim) {
        claim.approval = !!value(s, 2);
      } else if ((tag === 'SV1' || tag === 'SV2') && claim) {
        var at = tag === 'SV1' ? 2 : 3;
        var amount = cents(value(s, at));
        if (amount === null) {
          note('T1-NUMBER', tag === 'SV1' ? 'SV102' : 'SV203', claim.number, i, at, value(s, at) + ', which is not a number',
            'a number');
        }
        claim.lines.push({ at: i, amount: amount, pointers: tag === 'SV1' ? value(s, 7) : '' });
      }
    }
    return result(file, findings, claims);
  }

  /* One repair per rule and place in the file, however many claims show it. */
  function result(file, findings, claims) {
    var causes = [];
    var byKey = {};
    findings.forEach(function (f) {
      var key = f.rule + ' @ ' + f.place;
      if (!byKey[key]) {
        byKey[key] = { rule: f.rule, type: typeOf(f.rule), place: f.place, first: f, claims: [] };
        causes.push(byKey[key]);
      }
      if (f.claim !== null && byKey[key].claims.indexOf(f.claim) === -1) {
        byKey[key].claims.push(f.claim);
      }
    });
    return { file: file, findings: findings, causes: causes, claims: claims.length };
  }

  /* The one line that decides, element by element, with names, birth dates and member numbers covered. */
  function shownLine(file, finding) {
    var segment = file.segments[finding.at];
    var person = segment[0] === 'NM1' && (segment[1] === 'IL' || segment[1] === 'QC');
    return segment.map(function (text, index) {
      var covered = !!text && ((person && (index === 3 || index === 4 || index === 5 || index === 9)) ||
        (segment[0] === 'DMG' && index === 2));
      var wrong = index === finding.element && finding.rule !== 'T1-CUTOFF';
      return { text: covered ? '\u2592\u2592\u2592\u2592' : text, wrong: wrong, covered: covered };
    });
  }

  return {
    readFile: readFile,
    checkFile: checkFile,
    shownLine: shownLine,
    providerNumberOk: providerNumberOk,
    cents: cents,
    dollars: dollars
  };
}());

if (typeof module !== 'undefined') {
  module.exports = EdiChecks;
}

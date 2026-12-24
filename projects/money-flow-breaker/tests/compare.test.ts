import { compare, CsvError, findingsToCsv, parseCents, readRows } from 'money-flow-breaker/compare';
import { describe, expect, test } from 'vitest';

const HEAD = 'reference,date,amount,status\n';

describe('compare two exports', () => {
  test('one of each fault', () => {
    const ours = readRows(`${HEAD}a,2027-03-01,"1,000.00",posted\nb,2027-03-01,1000,posted\nc,2027-03-01,1000,posted\nd,2027-03-01,1000,posted\nf,2027-03-01,1000,paid\n`);
    const theirs = readRows(`${HEAD}a,2027-03-01,1000.00,executed\nb,2027-03-01,1000,executed\nb,2027-03-01,1000,executed\nc,2027-03-01,100,executed\ne,2027-03-01,1000,executed\nf,2027-03-01,1000,returned\n`);
    const { counts, findings } = compare(ours, theirs);
    expect(counts).toEqual({ matched: 2, 'only here': 1, 'only there': 1, twice: 1, 'different amount': 1, 'different status': 1 });
    const by = (o: string) => findings.filter((f) => f.outcome === o).map((f) => f.reference);
    expect([by('twice'), by('different amount'), by('only here'), by('only there'), by('different status')]).toEqual([['b'], ['c'], ['d'], ['e'], ['f']]);
  });
  test('equal amounts on one day are not mistaken for each other', () => {
    const ours = readRows(`${HEAD}x,2027-03-01,1000,posted\ny,2027-03-01,1000,posted\n`);
    const theirs = readRows(`${HEAD}y,2027-03-01,1000,executed\nz,2027-03-01,1000,executed\n`);
    expect(compare(ours, theirs).findings.map((f) => [f.reference, f.outcome])).toEqual([['x', 'only here'], ['y', 'matched'], ['z', 'only there']]);
  });
  test('an empty file, a wrong column, a bad amount and a file over 5 MB say what is wrong', () => {
    expect(() => readRows('')).toThrow('This list is empty');
    expect(() => readRows('a,b\n1,2\n')).toThrow('No column for reference. The columns are: a, b.');
    expect(() => readRows(`${HEAD}a,2027-03-01,lots,posted\n`)).toThrow('Line 2: "lots" in column amount is not an amount.');
    expect(() => readRows(`${HEAD}"a,1,1,x\n`)).toThrow('never closed');
    expect(() => readRows(HEAD + 'x'.repeat(5 * 1024 * 1024))).toThrow(CsvError);
  });
  test('a header with no rows is an empty list, not an error', () => {
    expect(compare(readRows(HEAD), readRows(`${HEAD}a,2027-03-01,1,paid\n`)).counts['only there']).toBe(1);
  });
  test('columns with other names can be chosen', () => {
    const text = 'when,what,gross,s\n2027-03-01,a,$12.30,paid\n';
    expect(readRows(text, { reference: 'what', date: 'when', amount: 'gross', status: 's' })).toEqual([{ reference: 'a', date: '2027-03-01', cents: 1230, status: 'paid' }]);
  });
  test('a list copied from a spreadsheet has tabs, and some exports have semicolons', () => {
    const want = [{ reference: 'a, b', date: '2027-03-01', cents: 100000, status: 'paid' }];
    expect(readRows('reference\tdate\tamount\tstatus\na, b\t2027-03-01\t1,000.00\tpaid\n')).toEqual(want);
    expect(readRows('reference;date;amount;status\n"a, b";2027-03-01;1000;paid\n')).toEqual(want);
    expect(readRows('"reference; ours",date,amount,status\n"a, b",2027-03-01,1000,paid\n')).toEqual(want);
  });
  test('money is whole cents', () => {
    expect(['1,000.00', '0.1', '-3.5', '(2.00)', '€7', '1.005', '1,00', ''].map(parseCents)).toEqual([100000, 10, -350, -200, 700, null, null, null]);
  });
  test('the download does not hand formulas to a spreadsheet', () => {
    const csv = findingsToCsv(compare([{ reference: '=1+1', date: '', cents: -500, status: 'a "b", c' }], []).findings);
    expect(csv).toBe(`result,side,reference,date,amount,status\nonly here,here,'=1+1,,-5.00,"a ""b"", c"\n`);
  });
});

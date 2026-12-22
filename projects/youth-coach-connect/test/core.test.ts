import assert from 'node:assert/strict';
import { test } from 'node:test';
import { health, newDesk, record, setRelease, snapshot, submit, ValidationError } from '../src/core';

const body = { topic: 'School stress' as const, message: 'Exams are a lot.' };

test('a retried send makes one request', () => {
  const desk = newDesk();
  const first = submit(desk, 'k1', body);
  const second = submit(desk, 'k1', body);
  assert.equal(second.duplicate, true);
  assert.equal(second.request.id, first.request.id);
  assert.equal(desk.requests.length, 1);
  assert.equal(health(desk).duplicatesStopped, 1);
});

test('risk language goes to the front of the queue', () => {
  const desk = newDesk();
  submit(desk, 'a', body);
  submit(desk, 'b', { topic: 'Sleep', message: 'I have been hurting myself.' });
  assert.equal(snapshot(desk).requests[0].urgent, true);
});

test('care requests go to a Care Navigator', () => {
  assert.equal(submit(newDesk(), 'k', { topic: 'Finding ongoing care', message: 'I need a therapist.' }).request.assignedTo, 'Care Navigator');
});

test('empty messages and unknown topics are refused', () => {
  assert.throws(() => submit(newDesk(), 'k', { topic: 'Sleep', message: ' ' }), ValidationError);
  assert.throws(() => submit(newDesk(), 'k', { topic: 'x', message: 'hi' }), ValidationError);
});

test('release 2.4.0 breaks phones that send no language, and rollback clears the alert', () => {
  const desk = newDesk();
  setRelease(desk, '2.4.0');
  assert.throws(() => submit(desk, 'k', body), TypeError);
  record(desk, false, 1, 'TypeError');
  assert.equal(health(desk).alert, true);
  setRelease(desk, '2.3.0');
  assert.equal(health(desk).alert, false);
  assert.equal(submit(desk, 'k', body).duplicate, false);
});

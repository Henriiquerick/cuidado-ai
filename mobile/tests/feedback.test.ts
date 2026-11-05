import assert from 'node:assert/strict';
import { test } from 'node:test';
import { prepareComment } from '../src/experience/feedback.ts';
import { createFeedbackSubmission, feedbackReasons, previewFeedbackChoice, validFeedbackReason } from '../src/experience/feedback.ts';
import { readFileSync } from 'node:fs';
import { createFeedbackSession } from '../src/experience/feedback-session.ts';

test('optional comment trims whitespace, keeps empty as null and enforces 500 characters', () => {
  assert.equal(prepareComment(' \n\t '), null);
  assert.equal(prepareComment('  Mais detalhes no mapa.  '), 'Mais detalhes no mapa.');
  assert.equal(prepareComment('á'.repeat(500)), 'á'.repeat(500));
  assert.throws(() => prepareComment('a'.repeat(501)));
  assert.throws(() => prepareComment('<b>texto</b>'));
  assert.throws(() => prepareComment('pessoa@example.invalid'));
});

test('positive and negative choices are distinct and incompatible reasons are rejected', () => {
  const positive = feedbackReasons(true).map(([code]) => code);
  const negative = feedbackReasons(false).map(([code]) => code);
  assert.equal(positive.length, 6); assert.equal(negative.length, 6);
  assert.deepEqual(positive.filter(code => negative.includes(code as never)), ['OTHER']);
  for (const helpful of [true, false]) {
    assert.equal(validFeedbackReason(helpful, null), true);
    for (const [code] of feedbackReasons(helpful)) assert.equal(validFeedbackReason(helpful, code), true);
    for (const [code] of feedbackReasons(!helpful)) assert.equal(validFeedbackReason(helpful, code), code === 'OTHER');
  }
  assert.equal(validFeedbackReason(true, 'USEFUL'), false);
});

test('new Preview wire payload is always v2 including OTHER/null; never emits legacy', () => {
  for (const helpful of [true, false]) {
    for (const reason of [null, ...feedbackReasons(helpful).map(([code]) => code)]) {
      assert.deepEqual(previewFeedbackChoice(helpful, reason), { helpful, reason_code: reason, taxonomy_version: 2 });
    }
    for (const reason of ['NOT_UNDERSTOOD', 'INCORRECT_DATA', 'MORE_DETAILS', 'MAP_UNHELPFUL', 'USEFUL']) {
      assert.throws(() => previewFeedbackChoice(helpful, reason as never));
      assert.ok(!feedbackReasons(helpful).some(([code]) => code === reason));
    }
    for (const [reason] of feedbackReasons(!helpful)) {
      if (reason !== 'OTHER') assert.throws(() => previewFeedbackChoice(helpful, reason));
    }
  }
});

test('sending state synchronously blocks duplicate taps and successful feedback cannot be resent', async () => {
  const submission = createFeedbackSubmission();
  let complete!: () => void;
  let calls = 0;
  const send = () => { calls++; return new Promise<void>(resolve => { complete = resolve; }); };
  assert.equal(submission.phase, 'idle');
  const pending = submission.run(send);
  assert.equal(submission.phase, 'sending');
  assert.equal(await submission.run(send), false);
  complete(); assert.equal(await pending, true);
  assert.equal(submission.phase, 'sent');
  assert.equal(await submission.run(send), false);
  assert.equal(calls, 1);
});

test('failed send allows explicit retry, without automatic resend', async () => {
  const submission = createFeedbackSubmission();
  await assert.rejects(submission.run(async () => { throw new Error('OFFLINE'); }));
  assert.equal(submission.phase, 'error');
  assert.equal(await submission.run(async () => {}), true);
  assert.equal(submission.phase, 'sent');
});

test('UI resets reason on changed answer, announces confirmation and preserves context', () => {
  const panel = readFileSync('src/components/feedback-panel.tsx', 'utf8');
  const form = readFileSync('src/components/feedback-form.tsx', 'utf8');
  const feedback = createFeedbackSession(async () => {});
  feedback.choose(true); feedback.selectReason('MAP_HELPFUL'); feedback.choose(false);
  assert.equal(feedback.getSnapshot().reason, null);
  assert.ok(form.includes('feedbackReasons(helpful).map'));
  assert.ok(form.includes('accessibilityLiveRegion="polite"'));
  assert.ok(form.includes("accessibilityState={{ busy: state === 'sending' }}"));
  assert.ok(!panel.includes("if (state === 'sent') return"));
  assert.ok(readFileSync('src/experience/feedback-session.ts', 'utf8').includes('clearTimeout(timer)'));
  assert.ok(form.includes('selected={reason === code}'));
  assert.ok(form.includes('editable={!locked}'));
});

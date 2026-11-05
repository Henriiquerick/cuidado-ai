import { useSyncExternalStore } from 'react';
import type { FeedbackSession } from '@/experience/feedback-session';
import FeedbackForm from './feedback-form';

export default function FeedbackPanel({ session }: { session: FeedbackSession }) {
  const state = useSyncExternalStore(session.subscribe, session.getSnapshot, session.getSnapshot);
  return <FeedbackForm {...state} onChoose={session.choose} onReason={session.selectReason}
    onComment={session.changeComment} onExpandComment={session.toggleComment} onSend={() => void session.send()} />;
}

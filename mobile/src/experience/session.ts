import { createQueryController } from '../risk/controller.ts';
import type { QueryState } from '../risk/controller.ts';
import type { Coordinates } from '../risk/client.ts';
import type { Assessment } from '../risk/contract.ts';
import type { LocationMode } from './map-model.ts';
import { consultationCamera, exploringCamera, validCamera } from './map-camera.ts';
import type { SessionCamera } from './map-camera.ts';
import { createFeedbackSession } from './feedback-session.ts';
import type { FeedbackInput, FeedbackSession } from './feedback-session.ts';

type Completed = { point: Coordinates; mode: LocationMode; state: Extract<QueryState, { assessment: Assessment }>;
  revision: number; feedback: FeedbackSession };
export type ExperienceState = { request: QueryState; current: Completed | null; notice: string | null;
  details: boolean; camera: SessionCamera | null; cameraCommand: number; exploring: boolean };

// One volatile current result, no history or persistence adapter. Route lifetimes do not own it.
export function createExperienceSession(query: (point: Coordinates, signal: AbortSignal) => Promise<Assessment>,
  feedback: (input: FeedbackInput, status: Assessment['status'], signal: AbortSignal) => Promise<void>) {
  let value: ExperienceState = { request: { kind: 'idle' }, current: null, notice: null,
    details: false, camera: null, cameraCommand: 0, exploring: false };
  const listeners = new Set<() => void>();
  let candidate: Coordinates | null = null;
  let pendingMode: LocationMode = 'DEVICE';
  let revision = 0;
  const update = (patch: Partial<ExperienceState>) => { value = { ...value, ...patch }; listeners.forEach(fn => fn()); };
  const controller = createQueryController(request => {
    if ('assessment' in request && candidate) {
      value.current?.feedback.cancelPending();
      const status = request.assessment.status;
      update({ request, current: { point: { ...candidate }, mode: pendingMode, state: request, revision: ++revision,
        feedback: createFeedbackSession((input, signal) => feedback(input, status, signal)) },
      camera: null, cameraCommand: value.cameraCommand + 1, exploring: false, details: false, notice: null });
      candidate = null;
    } else {
      update({ request, notice: request.kind === 'loading'
        ? (value.current ? 'Nova consulta em andamento. A avaliação e o ponto anteriores continuam visíveis até a conclusão.' : null)
        : request.kind === 'error' ? `${request.message}${value.current ? ' Exibindo a consulta anterior; sua localização não foi atualizada.' : ''}` : null });
      if (request.kind === 'error') candidate = null;
    }
  }, query, point => { candidate = point; });
  return {
    getSnapshot: () => value,
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
    run(mode: LocationMode, locate: (signal: AbortSignal) => Promise<Coordinates>) { pendingMode = mode; return controller.run(locate); },
    cancelPending() {
      if (value.request.kind !== 'loading') return;
      controller.cancel();
      update({ request: { kind: 'idle' }, notice: value.current
        ? 'Nova consulta cancelada. Exibindo a consulta anterior; sua localização não foi atualizada.' : 'Consulta cancelada. Nenhuma localização foi atualizada.' });
    },
    toggleDetails() { update({ details: !value.details }); },
    setCamera(camera: SessionCamera, resultRevision: number, command: number) {
      if (!value.current || resultRevision !== value.current.revision || command !== value.cameraCommand || !validCamera(camera)) return;
      update({ camera: { ...camera, center: { ...camera.center } }, exploring: exploringCamera(camera, value.current.point, value.current.mode) });
    },
    recenter() {
      if (!value.current) return;
      update({ camera: consultationCamera(value.current.point, value.current.mode), cameraCommand: value.cameraCommand + 1, exploring: false });
    },
    clear() {
      controller.cancel(); value.current?.feedback.cancelPending(); candidate = null;
      update({ request: { kind: 'idle' }, current: null, camera: null, details: false, exploring: false, notice: null, cameraCommand: value.cameraCommand + 1 });
    },
    release() { controller.cancel(); value.current?.feedback.cancelPending(); listeners.clear(); },
  };
}
export type ExperienceSession = ReturnType<typeof createExperienceSession>;

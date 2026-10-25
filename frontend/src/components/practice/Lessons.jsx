import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const LessonRow = ({ l, onLessons, kept }) => {
  const act = (what) => api.post(`/practice/lessons/${l.lesson_id}/${what}`).then(({ data }) => onLessons(data.lessons)).catch((e) => toast.error(errMsg(e)));
  return (
    <li data-testid={`lesson-${l.lesson_id}`} className="py-3">
      <p className="break-words text-sm text-ink">{l.text}</p>
      <div className="mt-2 flex gap-2">
        {!kept && <button type="button" onClick={() => act("keep")} data-testid={`lesson-keep-${l.lesson_id}`} className="btn btn-outline h-8 px-3 text-sm">Keep</button>}
        <button type="button" onClick={() => act("drop")} data-testid={`lesson-drop-${l.lesson_id}`} className="h-8 px-2 text-sm text-body hover:text-ink">Undo</button>
      </div>
    </li>
  );
};

export const Lessons = ({ lessons, onLessons }) => {
  const proposed = lessons.filter((l) => l.status === "proposed");
  const kept = lessons.filter((l) => l.status === "kept");
  return (
    <section data-testid="lessons-panel" className="rounded-panel border border-hairline bg-white p-5">
      <div className="flex items-baseline justify-between">
        <h3 className="text-lg font-medium tracking-[-0.01em] text-ink">Lessons to review</h3>
        <span className="eyebrow text-quiet">{proposed.length}</span>
      </div>
      {proposed.length ? <ul className="divide-y divide-hairline" data-testid="proposed-lessons">{proposed.map((l) => <LessonRow key={l.lesson_id} l={l} onLessons={onLessons} />)}</ul>
        : <p className="mt-2 text-sm text-body">Nothing to review. New lessons appear after each round.</p>}
      {kept.length > 0 && (
        <details className="mt-4 border-t border-hairline pt-3">
          <summary className="cursor-pointer text-sm text-body hover:text-ink" data-testid="kept-lessons-toggle">Kept lessons ({kept.length})</summary>
          <ul className="divide-y divide-hairline" data-testid="kept-lessons">{kept.map((l) => <LessonRow key={l.lesson_id} l={l} onLessons={onLessons} kept />)}</ul>
        </details>
      )}
    </section>
  );
};

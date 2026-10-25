import { Check, Undo2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const LessonRow = ({ l, onLessons, kept }) => {
  const act = (what) => api.post(`/practice/lessons/${l.lesson_id}/${what}`).then(({ data }) => onLessons(data.lessons)).catch((e) => toast.error(errMsg(e)));
  return (
    <li data-testid={`lesson-${l.lesson_id}`} className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-3">
      <p className="min-w-0 flex-1 text-sm text-slate-800 break-words">{l.text}</p>
      {!kept && (
        <button type="button" onClick={() => act("keep")} aria-label="Keep lesson" data-testid={`lesson-keep-${l.lesson_id}`}
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-emerald-600 text-white hover:bg-emerald-700"><Check className="h-4 w-4" /></button>
      )}
      <button type="button" onClick={() => act("drop")} aria-label="Undo lesson" data-testid={`lesson-drop-${l.lesson_id}`}
        className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-slate-300 text-slate-600 hover:bg-slate-100"><Undo2 className="h-4 w-4" /></button>
    </li>
  );
};

export const Lessons = ({ lessons, onLessons }) => {
  const proposed = lessons.filter((l) => l.status === "proposed");
  const kept = lessons.filter((l) => l.status === "kept");
  if (!proposed.length && !kept.length) return null;
  return (
    <section data-testid="lessons-panel" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      {proposed.length > 0 && (
        <>
          <h3 className="font-display text-lg font-bold text-slate-900">New lessons</h3>
          <p className="mb-3 text-sm text-slate-500">Tap the check to keep a lesson for the next round, or the arrow to drop it.</p>
          <ul className="space-y-2" data-testid="proposed-lessons">{proposed.map((l) => <LessonRow key={l.lesson_id} l={l} onLessons={onLessons} />)}</ul>
        </>
      )}
      {kept.length > 0 && (
        <>
          <h3 className={`font-display text-lg font-bold text-slate-900 ${proposed.length ? "mt-6" : ""}`}>Kept lessons</h3>
          <ul className="mt-3 space-y-2" data-testid="kept-lessons">{kept.map((l) => <LessonRow key={l.lesson_id} l={l} onLessons={onLessons} kept />)}</ul>
        </>
      )}
    </section>
  );
};

import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { Fold } from "../app/AppShell";

const Applied = ({ a, id }) => {
  const n = (a?.chat_count || 0) + (a?.calls || 0);
  return (
    <p className="mt-1 text-xs text-body" data-testid={`lesson-applied-${id}`}>
      Applied in {n} later chat{n === 1 ? "" : "s"}/call{n === 1 ? "" : "s"}
      {a?.chats?.map((c) => <a key={c.run_id} href={`#run-${c.run_id}`} className="ml-2 underline-offset-4 hover:text-ink hover:underline">{c.label}</a>)}
      {a?.calls > 0 && <Link to="/results" className="ml-2 underline-offset-4 hover:text-ink hover:underline">{a.calls} real call{a.calls === 1 ? "" : "s"}</Link>}
    </p>
  );
};

export const Lessons = ({ lessons, onLessons }) => {
  const [busy, setBusy] = useState(false);
  const proposed = lessons.filter((l) => l.status === "proposed");
  const kept = lessons.filter((l) => l.status === "kept");
  const l = proposed[0];
  const act = (lesson, what) => {
    setBusy(true);
    api.post(`/practice/lessons/${lesson.lesson_id}/${what}`).then(({ data }) => onLessons(data.lessons)).catch((e) => toast.error(errMsg(e))).finally(() => setBusy(false));
  };
  return (
    <div className="space-y-4">
      {l && (
        <section data-testid="lessons-panel" className="rounded-panel border border-hairline bg-white p-6 sm:p-8">
          <p className="eyebrow text-quiet">Lesson 1 of {proposed.length}</p>
          <p data-testid={`lesson-${l.lesson_id}`} className="mt-3 break-words text-[22px] leading-snug text-ink">{l.text}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button type="button" disabled={busy} onClick={() => act(l, "keep")} data-testid={`lesson-keep-${l.lesson_id}`} className="btn btn-lg btn-primary">Keep</button>
            <button type="button" disabled={busy} onClick={() => act(l, "drop")} data-testid={`lesson-drop-${l.lesson_id}`} className="btn btn-lg btn-outline">Undo</button>
          </div>
        </section>
      )}
      {kept.length > 0 && (
        <Fold title="Kept lessons" count={kept.length} testId="kept-lessons">
          <ul className="divide-y divide-hairline">
            {kept.map((k) => (
              <li key={k.lesson_id} className="flex items-start justify-between gap-3 py-3" data-testid={`lesson-${k.lesson_id}`}>
                <div className="min-w-0">
                  <p className="break-words text-[15px] text-ink">{k.text}</p>
                  <Applied a={k.applied} id={k.lesson_id} />
                </div>
                <button type="button" onClick={() => act(k, "drop")} data-testid={`lesson-drop-${k.lesson_id}`} className="shrink-0 text-sm text-body hover:text-ink">Undo</button>
              </li>
            ))}
          </ul>
        </Fold>
      )}
    </div>
  );
};

import { useEffect, useState } from "react";
import { Loader2, Send } from "lucide-react";
import { toast } from "sonner";
import { Textarea } from "../ui/textarea";
import { Button } from "../ui/button";
import { api, errMsg } from "../../lib/api";

export const TypeItInstead = ({ onCard, onClose }) => {
  const [questions, setQuestions] = useState(null);
  const [more, setMore] = useState(0);
  const [answers, setAnswers] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get("/calls/questions").then(({ data }) => { setQuestions(data.questions); setMore(data.more || 0); }).catch((e) => setError(errMsg(e)));
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post("/calls/typed", { answers: Object.entries(answers).map(([qid, text]) => ({ qid, text })) });
      onCard(data.card);
      toast.success("Added your answers to the card");
      onClose();
    } catch (err) {
      setError(errMsg(err, "Couldn't save. Try again."));
      setBusy(false);
    }
  };

  if (!questions) return <p className="mt-4 flex items-center gap-2 text-sm text-body"><Loader2 className="h-4 w-4 animate-spin" /> Loading questions…</p>;
  const filled = Object.values(answers).some((v) => v.trim());
  return (
    <form onSubmit={submit} data-testid="typed-form" className="mt-5 space-y-4 border-t border-hairline pt-5">
      {questions.map((q, i) => (
        <label key={q.qid} className="block">
          <span className="text-sm font-medium text-ink">{i + 1}. {q.text}</span>
          <Textarea data-testid={`typed-answer-${q.qid}`} value={answers[q.qid] || ""} rows={2}
            onChange={(e) => setAnswers((a) => ({ ...a, [q.qid]: e.target.value }))}
            className="mt-1.5 rounded-lg border-hairline bg-white text-sm" placeholder="Your answer (leave blank to skip)" />
        </label>
      ))}
      {more > 0 && <p className="text-sm text-body" data-testid="typed-more">{more} more after these.</p>}
      {error && <p data-testid="typed-error" className="text-sm font-medium text-red-600">{error}</p>}
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="ghost" onClick={onClose} data-testid="typed-cancel" className="rounded-full">Cancel</Button>
        <Button type="submit" disabled={!filled || busy} data-testid="typed-submit" className="rounded-lg bg-ink px-6 text-white hover:bg-[#2a2a2c]">
          {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />} Save answers
        </Button>
      </div>
    </form>
  );
};

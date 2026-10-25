import { Loader2, UserRound } from "lucide-react";
import { ConvResult } from "./ConvResult";

export const ChatBox = ({ conv, shown, assistantName }) => {
  const msgs = conv.messages.slice(0, shown);
  const typing = conv.status === "running" || (conv.status !== "failed" && shown < conv.messages.length) || conv.status === "queued";
  const c = conv.customer;
  return (
    <article data-testid={`conversation-${conv.conv_id}`} className="flex min-w-0 flex-col rounded-2xl border border-slate-200 bg-white p-4">
      <header className="flex items-start gap-3" data-testid={`customer-card-${conv.conv_id}`}>
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-600"><UserRound className="h-4 w-4" /></span>
        <div className="min-w-0">
          <p className="font-semibold text-slate-900">{c.name} <span className="ml-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">{c.type_label}</span></p>
          <p className="text-sm text-slate-600 break-words">{c.wants}</p>
        </div>
      </header>
      <ul className="mt-3 max-h-96 space-y-2 overflow-y-auto pr-1">
        {msgs.map((m, i) => (
          <li key={i} data-testid={`chat-msg-${conv.conv_id}-${i}`} className={`max-w-[88%] rounded-2xl px-3 py-2 text-sm break-words ${m.role === "assistant" ? "ml-auto bg-teal-700 text-white" : "bg-slate-100 text-slate-900"}`}>
            <span className="block text-[10px] font-semibold uppercase tracking-wide opacity-70">{m.role === "assistant" ? assistantName : c.name.split(" ")[0]}</span>{m.text}
          </li>
        ))}
        {typing && conv.status !== "failed" && <li className="flex items-center gap-2 text-xs text-slate-400"><Loader2 className="h-3 w-3 animate-spin" /> typing…</li>}
      </ul>
      {conv.status === "failed" && <p data-testid={`conv-failed-${conv.conv_id}`} className="mt-3 text-sm font-medium text-amber-700">{conv.error || "Couldn't finish this one"}</p>}
      {conv.status === "done" && shown >= conv.messages.length && conv.grade && <ConvResult conv={conv} />}
    </article>
  );
};

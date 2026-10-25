import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "../ui/dialog";
import { useAuth } from "../../context/AuthContext";
import { errMsg } from "../../lib/api";

export const JudgeLogin = () => {
  const { setUser } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await axios.post(`${process.env.REACT_APP_BACKEND_URL}/api/auth/password`, { email, password }, { withCredentials: true });
      setUser(data);
      navigate("/results");
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog>
      <DialogTrigger asChild>
        <button type="button" data-testid="judge-login-link" className="text-sm font-medium text-slate-500 underline-offset-4 hover:text-slate-800 hover:underline">Judge / demo login</button>
      </DialogTrigger>
      <DialogContent data-testid="judge-login-dialog" className="max-w-sm">
        <DialogHeader><DialogTitle>Judge / demo login</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email"
            data-testid="judge-email-input" className="h-11 w-full rounded-xl border border-slate-300 px-3" />
          <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password"
            data-testid="judge-password-input" className="h-11 w-full rounded-xl border border-slate-300 px-3" />
          {error && <p className="text-sm text-red-600" data-testid="judge-login-error">{error}</p>}
          <button type="submit" disabled={busy} data-testid="judge-login-submit" className="h-11 w-full rounded-full bg-slate-900 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60">
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </DialogContent>
    </Dialog>
  );
};

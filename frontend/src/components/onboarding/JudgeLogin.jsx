import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "../ui/dialog";
import { useAuth } from "../../context/AuthContext";
import { errMsg } from "../../lib/api";

const DefaultTrigger = (
  <button type="button" data-testid="judge-login-link" className="text-sm text-body underline-offset-4 hover:text-ink hover:underline">Judge / demo login</button>
);

export const JudgeLogin = ({ trigger = DefaultTrigger }) => {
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
  const input = "h-12 w-full rounded-lg border border-hairline px-3 text-base text-ink outline-none placeholder:text-quiet focus:border-ink";
  return (
    <Dialog>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent data-testid="judge-login-dialog" className="max-w-sm rounded-panel border-hairline shadow-none sm:rounded-panel">
        <DialogHeader>
          <DialogTitle className="text-xl font-medium tracking-[-0.02em]">Live demo</DialogTitle>
          <DialogDescription className="text-body">Sign in to the sample business account.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email"
            data-testid="judge-email-input" className={input} />
          <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password"
            data-testid="judge-password-input" className={input} />
          {error && <p className="text-sm text-red-700" data-testid="judge-login-error">{error}</p>}
          <button type="submit" disabled={busy} data-testid="judge-login-submit" className="btn btn-primary w-full">
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </DialogContent>
    </Dialog>
  );
};

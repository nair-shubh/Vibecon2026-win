import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppHeader } from "../components/onboarding/Shell";
import { useNextStep, NextButton } from "../components/app/nextStep";
import { Stepper } from "../components/onboarding/Stepper";
import { StepDetails } from "../components/onboarding/StepDetails";
import { StepFiles } from "../components/onboarding/StepFiles";
import { StepCustomers } from "../components/onboarding/StepCustomers";
import { StepVoice } from "../components/onboarding/StepVoice";
import { StepPlan } from "../components/onboarding/StepPlan";
import { DeleteAccount } from "../components/onboarding/DeleteAccount";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const usePaymentReturn = (ready, setBusiness, goTo) => {
  const [params, setParams] = useSearchParams();
  const [checking, setChecking] = useState(false);
  const handled = useRef(false);

  useEffect(() => {
    const payment = params.get("payment");
    if (!ready || !payment || handled.current) return;
    handled.current = true;
    const sessionId = params.get("session_id");
    setParams({}, { replace: true });
    goTo(5);
    (async () => {
      setChecking(true);
      try {
        if (payment === "success" && sessionId) {
          for (let i = 0; i < 10; i++) {
            const { data } = await api.get(`/payments/status/${sessionId}`);
            setBusiness(data.business);
            if (data.payment_status === "paid") {
              toast.success("Payment received. Thank you!");
              return;
            }
            await sleep(2000);
          }
        }
        const { data } = await api.post("/payments/refresh");
        setBusiness(data);
      } catch (e) {
        toast.error(errMsg(e));
      } finally {
        setChecking(false);
      }
    })();
  }, [ready, params]); // eslint-disable-line react-hooks/exhaustive-deps

  return checking;
};

export default function Onboarding() {
  const { user, logout } = useAuth();
  const { step: nextStep } = useNextStep();
  const navigate = useNavigate();
  const [state, setState] = useState(null);
  const [step, setStep] = useState(1);
  const [editing] = useState(() => new URLSearchParams(window.location.search).get("edit") === "1");
  const [saveState, setSaveState] = useState("idle");

  useEffect(() => {
    api.get("/onboarding").then(({ data }) => {
      if (data.business.onboarding_completed_at && !editing) return navigate("/card", { replace: true });
      setState(data);
      setStep(editing ? 1 : data.business.onboarding_step || 1);
    }).catch((e) => toast.error(errMsg(e, "We couldn't load your setup. Please refresh.")));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const setBusiness = useCallback((business) => setState((s) => ({ ...s, business })), []);
  const goTo = useCallback((n) => {
    setStep(n);
    window.scrollTo({ top: 0, behavior: "smooth" });
    api.put("/business/progress", { step: n }).then(({ data }) => setBusiness(data)).catch(() => {});
  }, [setBusiness]);

  const checking = usePaymentReturn(!!state, setBusiness, goTo);

  useEffect(() => {
    if (state && step === 5 && !checking && state.business.plan.status === "pending") {
      api.post("/payments/refresh").then(({ data }) => setBusiness(data)).catch(() => {});
    }
  }, [step, checking]); // eslint-disable-line react-hooks/exhaustive-deps

  const finish = async () => {
    await api.post("/onboarding/complete");
    navigate("/card");
  };

  const onLogout = async () => {
    await logout();
    navigate("/", { replace: true });
  };

  if (!state)
    return (
      <div data-testid="onboarding-loading" className="flex min-h-screen items-center justify-center bg-page">
        <Loader2 className="h-6 w-6 animate-spin text-quiet" />
      </div>
    );

  const b = state.business;
  const common = { onBusiness: setBusiness, onSaveState: setSaveState };
  return (
    <div data-testid="onboarding-page" className="min-h-screen bg-page">
      <AppHeader email={user?.email} saveState={saveState} onLogout={onLogout} />
      <main className="mx-auto max-w-5xl px-4 pb-20 pt-6 md:px-8 md:pt-10">
        {(
          <>
            {b.onboarding_completed_at && (
              <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-end md:justify-between" data-testid="settings-header">
                <div>
                  <h1 className="text-[28px] font-medium leading-tight tracking-[-0.02em] text-ink md:text-[32px]">Settings</h1>
                  <p className="mt-1 text-[15px] text-body">Your business details, files, customers, voice and plan.</p>
                </div>
                <NextButton step={nextStep} />
              </div>
            )}
            <Stepper step={step} furthest={b.furthest_step} completed={!!b.onboarding_completed_at} onGo={goTo} />
            <div className="mx-auto max-w-3xl">
              {step === 1 && <StepDetails business={b} {...common} onNext={() => goTo(2)} />}
              {step === 2 && <StepFiles files={state.files} onFiles={(files) => setState((s) => ({ ...s, files }))} onBack={() => goTo(1)} onNext={() => goTo(3)} />}
              {step === 3 && <StepCustomers contacts={state.contacts} onContacts={(contacts) => setState((s) => ({ ...s, contacts }))}
                onBack={() => goTo(2)} onNext={() => goTo(4)}
                onSkip={() => { goTo(4); api.put("/business/progress", { step: 4, customers_skipped: true }).then(({ data }) => setBusiness(data)); }} />}
              {step === 4 && <StepVoice business={b} voices={state.voices} {...common} onBack={() => goTo(3)} onNext={() => goTo(5)} />}
              {step === 5 && <StepPlan business={b} plans={state.plans} testMode={state.stripe_test_mode} checking={checking} onBusiness={setBusiness} onBack={() => goTo(4)} onFinish={finish} />}
            </div>
            {b.onboarding_completed_at && <DeleteAccount />}
          </>
        )}
      </main>
    </div>
  );
}

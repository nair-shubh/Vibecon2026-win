import { useNavigate } from "react-router-dom";
import { useAuth, startLogin } from "../context/AuthContext";
import { LandingNav } from "../components/landing/Nav";
import { Hero } from "../components/landing/Hero";
import { ProductPreview } from "../components/landing/Preview";
import { HowItWorks } from "../components/landing/HowItWorks";
import { Stats } from "../components/landing/Stats";
import { Pricing } from "../components/landing/Pricing";
import { FinalCta, Footer } from "../components/landing/Footer";

export default function Landing() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const onStart = () => (user ? navigate("/onboarding") : startLogin());
  return (
    <div data-testid="landing-page" className="relative min-h-screen bg-white">
      <LandingNav onStart={onStart} onSignIn={onStart} signedIn={!!user} />
      <Hero onStart={onStart} signedIn={!!user} />
      <div className="container-x relative z-10 -mt-28 md:-mt-40">
        <ProductPreview />
      </div>
      <HowItWorks />
      <Stats />
      <Pricing onStart={onStart} />
      <FinalCta onStart={onStart} />
      <Footer />
    </div>
  );
}

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { api } from "../lib/api";
import { useAuth, startLogin } from "../context/AuthContext";
import { LandingNav } from "../components/landing/Nav";
import { Hero } from "../components/landing/Hero";
import { ProductFilm } from "../components/landing/Film";
import { Story, Bento, Split } from "../components/landing/Sections";
import { Testimonial } from "../components/landing/Testimonial";
import { Stats } from "../components/landing/Stats";
import { Pricing } from "../components/landing/Pricing";
import { FinalCta, Footer } from "../components/landing/Footer";
import { reducedMotion } from "../components/landing/Reveal";

const useSmoothScroll = () => {
  useEffect(() => {
    if (reducedMotion()) return undefined;
    const lenis = new Lenis({ lerp: 0.1, anchors: { offset: -80 } });
    let id = requestAnimationFrame(function raf(time) { lenis.raf(time); id = requestAnimationFrame(raf); });
    return () => { cancelAnimationFrame(id); lenis.destroy(); };
  }, []);
};

export default function Landing() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [preview, setPreview] = useState(null);
  useEffect(() => { api.get("/public/demo-preview").then(({ data }) => setPreview(data.available ? data : null)).catch(() => {}); }, []);
  useSmoothScroll();
  const onStart = () => (user ? navigate("/onboarding") : startLogin());
  return (
    <div data-testid="landing-page" className="relative min-h-screen overflow-x-clip bg-white">
      <LandingNav onStart={onStart} onSignIn={onStart} signedIn={!!user} />
      <Hero onStart={onStart} signedIn={!!user} />
      <div className="bg-black pb-20 md:pb-28">
        <div className="mx-auto w-full max-w-[1200px] px-4 sm:px-6"><ProductFilm preview={preview} /></div>
      </div>
      <Story data={preview} />
      <Bento data={preview} />
      <Split data={preview} />
      <Testimonial />
      <Stats />
      <Pricing onStart={onStart} />
      <FinalCta onStart={onStart} signedIn={!!user} />
      <Footer />
    </div>
  );
}

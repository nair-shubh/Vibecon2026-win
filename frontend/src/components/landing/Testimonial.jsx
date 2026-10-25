import { Reveal } from "./Reveal";

export const Testimonial = () => (
  <section data-testid="testimonial" className="bg-white py-24 md:py-32">
    <div className="mx-auto grid w-full max-w-[1200px] grid-cols-1 items-center gap-12 px-5 sm:px-6 lg:grid-cols-12 lg:gap-16">
      <div className="flex justify-center lg:col-span-5 lg:justify-start">
        <div className="w-[300px] rounded-[44px] bg-[rgb(17,17,18)] p-[10px] sm:w-[320px]">
          <video controls playsInline preload="metadata" poster="/media/testimonial-poster.jpg" className="aspect-[9/16] w-full rounded-[34px] bg-black object-cover" data-testid="testimonial-video">
            <source src="/media/testimonial.mp4" type="video/mp4" />
            <track kind="captions" src="/media/testimonial.vtt" srcLang="en" label="English" default />
          </video>
        </div>
      </div>
      <Reveal className="lg:col-span-7">
        <span className="font-mono text-[12px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]">From a customer</span>
        <blockquote className="mt-5 text-[32px] font-medium leading-[1.12] tracking-[-0.03em] text-[rgb(17,17,18)] md:text-[48px]" data-testid="testimonial-quote">
          “She was learning from client to client, and has gotten better over time.”
        </blockquote>
        <p className="mt-6 max-w-[520px] text-[17px] leading-relaxed text-[rgb(80,87,97)]">“I just gave her the files… I didn't need to keep teaching her what I like and didn't like.”</p>
        <p className="mt-8 font-mono text-[12px] uppercase tracking-[0.08em] text-[rgb(17,17,18)]" data-testid="testimonial-attribution">Chris · CCR Architecture</p>
      </Reveal>
    </div>
  </section>
);

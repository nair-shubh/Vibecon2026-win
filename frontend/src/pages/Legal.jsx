import { Logo } from "../components/Logo";
import { Footer } from "../components/landing/Footer";

const UPDATED = "October 2026";

const TERMS = [
  ["What Booked is", "Booked lets a small-business owner set up an AI phone assistant (\"Ava\"). Ava learns the business from its website, uploaded files and short teaching calls, practices with pretend customers, and, once it passes a driving test, calls customers the owner says agreed to be contacted and books them into the owner's open times."],
  ["Your account", "You sign in with Google or, for the demo account only, with an email and password. Keep your sign-in private. You're responsible for what happens in your account."],
  ["Who Ava may call", "You may only add people who agreed to be contacted by your business, and you must tick the consent box for them. Ava says it is an AI assistant and that the call is recorded at the start of every call, only calls within local calling hours, and stops and adds the person to your Do Not Call list if they ask. You're responsible for following the calling and marketing laws that apply to your business."],
  ["Your business facts", "Ava only tells customers what's on your business card. Check your card: you're responsible for its prices, hours and other facts being right."],
  ["Payments", "Plans are $30/month or a one-time $19 founding member payment, charged through Stripe. If you turn on payment links, customers pay you through Stripe Checkout. Booked never sees or stores card numbers."],
  ["AI can make mistakes", "Ava is software and can get things wrong. Practice, the driving test and the lessons you approve reduce mistakes but can't remove them. Booked is provided as is, without guarantees of any number of bookings."],
  ["Stopping", "You can pause all calling at any time and stop using Booked whenever you like. We may suspend accounts that call people who didn't agree to be contacted."],
  ["Contact", "Booked is run by its owner as a project for VibeCon SF 2026. If a business called you using Booked, contact that business directly: it decides who Ava calls and holds your booking."],
];

const PRIVACY = [
  ["What we collect", "Your Google sign-in name, email and picture (or the demo account's email); your business details, website address and the files you upload; the customers you add (name, phone, optional email, consent); and call recordings, transcripts, summaries, grades and bookings."],
  ["Calls", "Teaching calls and customer calls are placed and recorded through Retell AI. Recordings and transcripts are kept so you can review calls and so Ava can learn. Every call says it is recorded at the start."],
  ["AI processing", "To study your business, run practice, grade calls and suggest lessons, text from your card, files and transcripts is sent to AI models (Anthropic Claude and others) through the Emergent LLM key. We don't use it for anything else."],
  ["Payments", "Payments are handled by Stripe. We store payment status, amounts and Stripe session IDs, never card numbers."],
  ["Email", "Welcome emails and booking confirmations are sent through Resend, using the email address you or your customer gave."],
  ["Files", "Uploaded files and copied call recordings are kept in object storage linked to your account."],
  ["Do Not Call", "If someone asks Ava to stop, they're added to that business's Do Not Call list and won't be called again. The list is kept even if the demo is reset."],
  ["Sharing", "We don't sell your data. It's shared only with the services above, as needed to run Booked. The landing page shows numbers from the made-up sample business only."],
  ["Your choices", "You can edit or delete facts on your card, pause calling and remove customers. For anything else, or if a business called you using Booked, contact that business directly: it controls the customer data in its account."],
  ["Deleting your account", "Settings → Delete account permanently removes your business, card, files, customers, calls, recordings, bookings, practice and lessons. We keep only one-way SHA-256 hashes of phone numbers that asked not to be called (no names), so they're never called again by anyone."],
];

const Legal = ({ title, items, testId }) => (
  <div data-testid={testId} className="min-h-screen bg-white">
    <header className="border-b border-hairline">
      <div className="container-x flex h-16 items-center"><Logo /></div>
    </header>
    <main className="container-x section-y">
      <div className="grid grid-cols-1 gap-10 md:grid-cols-12 md:gap-8">
        <div className="md:col-span-4">
          <p className="eyebrow text-quiet">Updated {UPDATED}</p>
          <h1 className="mt-3 text-[36px] leading-tight text-ink md:text-[48px]">{title}</h1>
          <p className="mt-4 text-[15px] text-body">Plain English, no fine print.</p>
        </div>
        <div className="space-y-10 md:col-span-8">
          {items.map(([h, body]) => (
            <section key={h}>
              <h2 className="text-xl text-ink">{h}</h2>
              <p className="mt-2 text-[15px] leading-relaxed text-body">{body}</p>
            </section>
          ))}
        </div>
      </div>
    </main>
    <Footer />
  </div>
);

export const Terms = () => <Legal title="Terms" items={TERMS} testId="terms-page" />;
export const Privacy = () => <Legal title="Privacy" items={PRIVACY} testId="privacy-page" />;

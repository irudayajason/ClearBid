// D-017: an account without a verified mobile number, on a server that requires two-step verification, can only add one.
// D-019: when codes go by email there is no number to add: the person confirms their address with a code sent to it.
import { FormEvent, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { OtpChallenge } from "../api/client";
import { Hero, OtpForm } from "./Login";

export function TwoStepSetup({ me, onDone }: { me: Me; onDone: () => void }) {
  const [phone, setPhone] = useState("");
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const byEmail = me.two_step?.channel === "email";

  async function send(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      setChallenge(await (byEmail ? api.verifyEmail() : api.addPhone(phone)));
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : "Could not reach the server");
    }
  }
  return (
    <main className="signin">
      <Hero title={`One more step, ${me.display_name.split(" ")[0]}.`} />
      <div className="signin-side">
      {challenge ? (
        <OtpForm challenge={challenge} onChallenge={setChallenge} onDone={onDone} onBack={() => setChallenge(null)} />
      ) : byEmail ? (
        <form className="signin-form" onSubmit={send}>
          <h2>Confirm your email</h2>
          <p>We email a 6-digit code to <strong>{me.email}</strong>. After that, each sign-in asks for a new code sent there.</p>
          {error && <p className="error" role="alert">{error}</p>}
          <button type="submit" className="primary">Email me the code</button>
        </form>
      ) : (
        <form className="signin-form" onSubmit={send}>
          <h2>Turn on two-step verification</h2>
          <label className="field"><span>Mobile number</span>
            <input type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} required placeholder="98765 43210" autoComplete="tel" aria-label="Mobile number" /></label>
          <p className="quiet-text small">Indian numbers can be typed with or without +91. Other countries: start with + and the country code.</p>
          {error && <p className="error" role="alert">{error}</p>}
          <button type="submit" className="primary">Send the code</button>
        </form>
      )}
      </div>
    </main>
  );
}

// Sign-in (D-017): email and password or Google, then a one-time code when two-step is on, sent to the person's mobile or
// (D-019) to their email. New people can create an account (it joins this organisation as a Viewer until an administrator
// gives them roles). With email codes a forgotten password is reset with a code sent to the address.
import { CSSProperties, FormEvent, Fragment, useEffect, useState } from "react";
import { BubbleNav } from "../components/BubbleNav";
import { api, ApiError } from "../api";
import type { AuthOptions, OtpChallenge } from "../api/client";

type Mode = "signin" | "signup" | "otp" | "forgot" | "reset";

function msg(err: unknown) {
  return err instanceof ApiError ? err.problem.title + (err.problem.detail ? `: ${err.problem.detail}` : "") : "Could not reach the server";
}

export function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<Mode>("signin");
  const [opts, setOpts] = useState<AuthOptions | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.authOptions().then(setOpts).catch(() => setOpts(null));
    // Back from Google: either an error, or a code was sent to the person's mobile.
    const q = new URLSearchParams(window.location.search);
    if (q.get("signin_error")) setError(q.get("signin_error"));
    if (q.get("otp")) {
      setChallenge({ next: "otp", challenge_id: q.get("otp")!, phone_hint: q.get("hint") ?? "your mobile", expires_in: 300, purpose: "login",
        dev_code: q.get("dev") ?? undefined });
      setMode("otp");
    }
    if (q.get("otp") || q.get("signin_error")) window.history.replaceState(null, "", window.location.pathname);
  }, []);

  async function run(f: () => Promise<void>) {
    setError(null);
    setBusy(true);
    try {
      await f();
    } catch (err) {
      setError(msg(err));
    } finally {
      setBusy(false);
    }
  }

  const signin = (e: FormEvent) => { e.preventDefault(); run(async () => {
    const step = await api.login(email, password);
    if (step && step.next === "otp") { setChallenge(step); setMode("otp"); } else onDone();
  }); };

  const byEmail = opts?.otp_channel === "email";
  const signup = (e: FormEvent) => { e.preventDefault(); run(async () => {
    const ch = await api.signup({ display_name: name.trim(), email: email.trim(), password, ...(byEmail ? {} : { phone }) });
    setChallenge(ch);
    setNote(ch.first_account ? "You are the first person here, so your account is the administrator." : "Your account starts as a Viewer. An administrator gives you your roles.");
    setMode("otp");
  }); };

  const forgot = (e: FormEvent) => { e.preventDefault(); run(async () => {
    setChallenge(await api.forgotPassword(email.trim()));
    setMode("reset");
  }); };
  const toSignin = (text: string | null = null) => { setMode("signin"); setChallenge(null); setError(null); setNote(text); };

  return (
    <main className="signin">
      <Hero />
      <div className="signin-side">
        {mode === "otp" && challenge ? (
          <OtpForm challenge={challenge} note={note} onChallenge={setChallenge} onDone={onDone} onBack={() => toSignin()} />
        ) : mode === "reset" && challenge ? (
          <ResetForm challenge={challenge} onChallenge={setChallenge} onDone={() => toSignin("Your password is changed. Sign in with the new one.")}
            onBack={() => toSignin()} />
        ) : mode === "forgot" ? (
          <form className="signin-form" onSubmit={forgot}>
            <div>
              <h2>Forgot your password?</h2>
              <p className="quiet-text small" style={{ marginTop: 4 }}>We email you a 6-digit code. With it you choose a new password.</p>
            </div>
            <label className="field"><span>Email</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" aria-label="Email" autoFocus /></label>
            {error && <p className="error" role="alert">{error}</p>}
            <button type="submit" className="primary" disabled={busy}>{busy ? "Sending…" : "Email me a code"}</button>
            <div className="otp-links"><button type="button" className="linklike" onClick={() => toSignin()}>Back to sign in</button></div>
          </form>
        ) : (
          <form className="signin-form" onSubmit={mode === "signin" ? signin : signup}>
            <div>
              <h2>{mode === "signin" ? "Welcome back" : "Create your account"}</h2>
              {note && mode === "signin" && <p className="ok small" role="status">{note}</p>}
              <p className="quiet-text small" style={{ marginTop: 4 }}>{mode === "signin" ? "Sign in to ClearBid." : "You join as a Viewer until an administrator gives you roles."}</p>
            </div>
            {opts?.signup && (
              <BubbleNav label="Sign in or create an account" active={mode} onSelect={(k) => { setError(null); setNote(null); setMode(k as Mode); }}
                items={[{ key: "signin", label: "Sign in" }, { key: "signup", label: "Create account" }]} />
            )}
            {opts?.google && (
              <>
                <a className="google-btn" href={api.googleStartUrl}>
                  <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>
                  {mode === "signin" ? "Sign in with Google" : "Sign up with Google"}
                </a>
                <p className="or-line"><span>or with email</span></p>
              </>
            )}
            {mode === "signup" && (
              <label className="field rise"><span>Your name</span><input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" aria-label="Your name" /></label>
            )}
            <label className="field"><span>Email</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" aria-label="Email" /></label>
            <label className="field"><span>Password{mode === "signup" && " (at least 12 characters)"}</span>
              <input type="password" value={password} minLength={mode === "signup" ? 12 : undefined} onChange={(e) => setPassword(e.target.value)} required
                autoComplete={mode === "signup" ? "new-password" : "current-password"} aria-label="Password" /></label>
            {mode === "signin" && opts?.password_reset && (
              <button type="button" className="linklike forgot-link" onClick={() => { setError(null); setNote(null); setMode("forgot"); }}>Forgot password?</button>
            )}
            {mode === "signup" && !byEmail && (
              <label className="field rise"><span>Mobile number, for the sign-in code</span>
                <input type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} required placeholder="98765 43210" autoComplete="tel" aria-label="Mobile number" /></label>
            )}
            {error && <p className="error" role="alert">{error}</p>}
            <button type="submit" className="primary" disabled={busy}>{busy ? "Please wait…" : mode === "signin" ? "Sign in" : "Create account"}</button>
            {opts?.two_step_required && <p className="quiet-text small">Two-step verification is on: after your password {opts.code_fixed ?? opts.sms_provider === "fixed"
              ? "you enter your sign-in code" : byEmail ? "we email you a 6-digit code" : "we send a 6-digit code to your mobile"}.</p>}
            {mode === "signup" && byEmail && <p className="quiet-text small">We email you a code to confirm the address.</p>}
          </form>
        )}
      </div>
    </main>
  );
}

const HOW = ["Upload the files", "Every page read", "Decide with sources"];

/** The left side: what the desk does, said once, with the three steps lighting up in turn. */
export function Hero({ title }: { title?: string }) {
  const [on, setOn] = useState(0);
  useEffect(() => { const t = setInterval(() => setOn((n) => (n + 1) % HOW.length), 2400); return () => clearInterval(t); }, []);
  const words = (title ?? "Read a tender once, properly.").split(" ");
  return (
    <section className="signin-hero">
      <span className="eyebrow" style={{ color: "var(--ember)" }}>ClearBid</span>
      <h1>{words.map((w, i) => (
        <Fragment key={i}><span className="w" style={{ "--d": `${80 + i * 70}ms` } as CSSProperties}>{w === "properly." ? <em>{w}</em> : w}</span>{i < words.length - 1 ? " " : ""}</Fragment>
      ))}</h1>
      <p className="lede">Upload the RFP, the GeM bid and any corrigenda. Every page is read, every requirement keeps its page and quote, and nothing is final until your team reviews it.</p>
      <ol className="how" aria-label="How it works">
        {HOW.map((h, i) => <li key={h} className={i === on ? "on" : ""}><span className="how-n num">{i + 1}</span>{h}</li>)}
      </ol>
    </section>
  );
}

/** The one-time code step. Used after sign-in, after sign-up, and when a signed-in person adds their number.
 * With the "fixed" provider (one person's own machine) nothing is sent and the code is never shown: the person knows it. */
export function OtpForm({ challenge, note, onChallenge, onDone, onBack }: { challenge: OtpChallenge; note?: string | null;
  onChallenge: (c: OtpChallenge) => void; onDone: () => void; onBack?: () => void }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(30);
  const [fixed, setFixed] = useState(false);
  useEffect(() => {
    api.authOptions().then((o) => setFixed(o.code_fixed ?? o.sms_provider === "fixed")).catch(() => setFixed(false));
  }, []);
  const byEmail = challenge.channel === "email";
  useEffect(() => {
    setWait(30);
    const t = setInterval(() => setWait((w) => Math.max(0, w - 1)), 1000);
    return () => clearInterval(t);
  }, [challenge.challenge_id, challenge.dev_code]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.verifyOtp(challenge.challenge_id, code.trim());
      onDone();
    } catch (err) {
      setError(msg(err));
      setCode("");
    } finally {
      setBusy(false);
    }
  }
  async function resend() {
    setError(null);
    try {
      onChallenge(await api.resendOtp(challenge.challenge_id));
      setInfo("A new code was sent.");
    } catch (err) {
      setError(msg(err));
    }
  }
  return (
    <form className="signin-form" onSubmit={submit}>
      <h2>{challenge.purpose === "enroll" && !fixed ? (byEmail ? "Confirm your email" : "Confirm your mobile number") : "Enter your sign-in code"}</h2>
      {note && <p className="quiet-text">{note}</p>}
      {fixed ? null : <SentTo challenge={challenge} />}
      <DevCode challenge={challenge} />
      <label className="field"><span>Code</span>
        <input className="otp-input num" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 8))} inputMode="numeric"
          autoComplete="one-time-code" pattern="\d{4,8}" required autoFocus aria-label="One-time code" /></label>
      {error && <p className="error" role="alert">{error}</p>}
      {info && !error && <p className="ok small">{info}</p>}
      <button type="submit" className="primary" disabled={busy || code.length < 4}>{busy ? "Checking…" : "Continue"}</button>
      <div className="otp-links">
        {!fixed && <button type="button" className="linklike" disabled={wait > 0} onClick={resend}>{wait > 0 ? `Send a new code in ${wait} s` : "Send a new code"}</button>}
        {onBack && <button type="button" className="linklike" onClick={onBack}>Use another account</button>}
      </div>
    </form>
  );
}

function SentTo({ challenge }: { challenge: OtpChallenge }) {
  return challenge.channel === "email"
    ? <p>We emailed a 6-digit code to <strong className="num">{challenge.phone_hint}</strong>. It is valid for 5 minutes. Not there? Look in spam.</p>
    : <p>We sent a 6-digit code to <strong className="num">{challenge.phone_hint}</strong>. It is valid for 5 minutes.</p>;
}

function DevCode({ challenge }: { challenge: OtpChallenge }) {
  if (!challenge.dev_code) return null;
  return <p className="dev-note" role="note">Development mode, no {challenge.channel === "email" ? "email" : "SMS"} is sent. Your code is <strong className="num">{challenge.dev_code}</strong>.</p>;
}

/** D-019: the emailed code and a new password. Every session of the account ends; the person then signs in again. */
function ResetForm({ challenge, onChallenge, onDone, onBack }: { challenge: OtpChallenge; onChallenge: (c: OtpChallenge) => void;
  onDone: () => void; onBack: () => void }) {
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (pw !== pw2) { setError("The two passwords are not the same."); return; }
    setError(null);
    setBusy(true);
    try {
      await api.resetPassword(challenge.challenge_id, code.trim(), pw);
      onDone();
    } catch (err) {
      setError(msg(err));
    } finally {
      setBusy(false);
    }
  }
  async function resend() {
    setError(null);
    try { onChallenge(await api.resendOtp(challenge.challenge_id)); } catch (err) { setError(msg(err)); }
  }
  return (
    <form className="signin-form" onSubmit={submit}>
      <h2>Choose a new password</h2>
      <p>If <strong className="num">{challenge.phone_hint}</strong> has an account, we emailed it a 6-digit code. It is valid for 5 minutes.</p>
      <DevCode challenge={challenge} />
      <label className="field"><span>Code</span>
        <input className="otp-input num" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 8))} inputMode="numeric"
          autoComplete="one-time-code" required autoFocus aria-label="One-time code" /></label>
      <label className="field"><span>New password (at least 12 characters)</span>
        <input type="password" value={pw} minLength={12} onChange={(e) => setPw(e.target.value)} required autoComplete="new-password" aria-label="New password" /></label>
      <label className="field"><span>New password again</span>
        <input type="password" value={pw2} minLength={12} onChange={(e) => setPw2(e.target.value)} required autoComplete="new-password" aria-label="New password again" /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit" className="primary" disabled={busy || code.length < 4}>{busy ? "Saving…" : "Set new password"}</button>
      <div className="otp-links">
        <button type="button" className="linklike" onClick={resend}>Send a new code</button>
        <button type="button" className="linklike" onClick={onBack}>Back to sign in</button>
      </div>
    </form>
  );
}

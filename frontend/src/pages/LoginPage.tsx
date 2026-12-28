import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Fingerprint,
  LockKeyhole,
  ShieldCheck,
  Workflow,
} from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";

export function LoginPage({
  username,
  demoMode,
  publicDemoMode = false,
  busy,
  error,
  onLogin,
  onGuestDemo,
}: {
  username: string;
  demoMode: boolean;
  publicDemoMode?: boolean;
  busy: boolean;
  error: string | null;
  onLogin: (username: string, password: string) => Promise<void>;
  onGuestDemo?: () => Promise<void>;
}) {
  const [user, setUser] = useState(username);
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  return (
    <main className="login-page">
      <section className="login-story" aria-label="About Relay">
        <div>
          <div className="login-brand">
            <span className="login-mark" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
                <path d="M4 13 11.5 3H17L9.5 13H4Z" fill="#A5B4FC" />
                <path d="m8.5 21 7.5-10h5.5L14 21H8.5Z" fill="white" />
                <circle cx="19" cy="5.5" r="2.2" fill="#34D399" />
              </svg>
            </span>
            <span><strong>Relay</strong><small>Agent Trust Network</small></span>
          </div>

          <p className="login-kicker">CONTROL FOR COLLABORATIVE AI</p>
          <h1>Trust starts with knowing who is in control.</h1>
          <p className="login-lead">
            Sign in to coordinate verified agents, inspect their evidence, and make the final decision.
          </p>

          <div className="login-proof-list">
            <Proof icon={Fingerprint} title="Verified identities" detail="Every agent has a signed identity and an accountable owner." />
            <Proof icon={Workflow} title="Visible collaboration" detail="Follow every handoff from request to recommendation." />
            <Proof icon={ShieldCheck} title="Human authority" detail="Approve, reject, stop, or quarantine at any time." />
          </div>
        </div>
        <p className="login-footnote"><span /> Local synthetic demonstration · Works offline</p>
      </section>

      <section className="login-access" aria-label="Operator sign in">
        <motion.div
          className="login-card"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.28, ease: "easeOut" }}
        >
          <div className="login-lock"><LockKeyhole className="w-5 h-5" /></div>
          <p className="eyebrow">OPERATOR ACCESS</p>
          <h2>Welcome to Relay</h2>
          <p className="login-card-copy">Sign in to open your local agent workspace.</p>

          <form
            className="login-form"
            onSubmit={(event) => {
              event.preventDefault();
              void onLogin(user.trim(), password);
            }}
          >
            <label htmlFor="login-username">Username</label>
            <input
              id="login-username"
              name="username"
              autoComplete="username"
              required
              maxLength={80}
              value={user}
              onChange={(event) => setUser(event.target.value)}
            />

            <div className="login-label-row">
              <label htmlFor="login-password">Password</label>
              <span>8-hour local session</span>
            </div>
            <div className="password-field">
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                maxLength={200}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff /> : <Eye />}
              </button>
            </div>

            {error && <div className="login-error" role="alert">{error}</div>}

            <button className="login-submit" type="submit" disabled={busy}>
              {busy ? <><span className="login-spinner" />Signing in…</> : <>Enter workspace <ArrowRight /></>}
            </button>
          </form>

          {demoMode && (
            <div className="demo-access">
              <div><CheckCircle2 /><span><strong>Demo access</strong><small>operator · relay-demo</small></span></div>
              <button type="button" onClick={() => { setUser("operator"); setPassword("relay-demo"); }}>
                Use demo login
              </button>
            </div>
          )}

          {publicDemoMode && onGuestDemo && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void onGuestDemo()}
              className="mt-3 w-full py-2.5 px-4 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-800 text-xs font-semibold hover:bg-indigo-100 disabled:opacity-50"
            >
              Try Isolated Guest Demo (separate synthetic sandbox)
            </button>
          )}

          <p className="login-privacy">Credentials stay on this device and are never sent to an external service.</p>
        </motion.div>
      </section>
    </main>
  );
}

function Proof({ icon: Icon, title, detail }: { icon: typeof ShieldCheck; title: string; detail: string }) {
  return (
    <div className="login-proof">
      <span><Icon /></span>
      <div><strong>{title}</strong><p>{detail}</p></div>
    </div>
  );
}

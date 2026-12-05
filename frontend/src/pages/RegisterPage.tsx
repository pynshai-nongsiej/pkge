import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ArrowRight, Loader2, Lock, Mail, User } from "lucide-react";
import { AuthLayout } from "./AuthLayout";
import { useAuthStore } from "@/store/auth";

export function RegisterPage() {
  const { register, status, error, clearError } = useAuthStore();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (status === "authenticated") return <Navigate to="/" replace />;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    clearError();
    try {
      await register(email.trim(), password, displayName.trim());
      navigate("/", { replace: true });
    } catch {
      /* error surfaced by store */
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout>
      <div className="mb-8 lg:hidden">
        <p className="text-lg font-bold text-white">PKGE</p>
      </div>
      <h2 className="text-2xl font-bold tracking-tight text-white">Create your account</h2>
      <p className="mt-1.5 text-sm text-ink-400">Start building a knowledge graph you can trust.</p>

      <form onSubmit={submit} className="mt-7 space-y-4">
        <div>
          <label className="label" htmlFor="name">
            Display name
          </label>
          <div className="relative">
            <User size={15} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
            <input
              id="name"
              required
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              className="input pl-10"
              placeholder="Ada Lovelace"
            />
          </div>
        </div>
        <div>
          <label className="label" htmlFor="email">
            Email
          </label>
          <div className="relative">
            <Mail size={15} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
            <input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="input pl-10"
              placeholder="you@example.com"
            />
          </div>
        </div>
        <div>
          <label className="label" htmlFor="password">
            Password
          </label>
          <div className="relative">
            <Lock size={15} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
            <input
              id="password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="input pl-10"
              placeholder="At least 8 characters"
            />
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-rose/30 bg-rose/10 px-3.5 py-2.5 text-sm text-rose">{error}</div>
        )}

        <button type="submit" disabled={submitting} className="btn-primary w-full">
          {submitting ? <Loader2 size={16} className="animate-spin" /> : <ArrowRight size={16} />}
          {submitting ? "Creating…" : "Create account"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-ink-400">
        Already have an account?{" "}
        <Link to="/login" className="font-semibold text-accent-soft hover:text-white">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}

'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Mail, KeyRound, ShieldAlert, CheckCircle2, ArrowRight, Lock, Eye, EyeOff, Scale } from 'lucide-react';

/* ─── Password input with toggle helper (defined outside to preserve cursor focus) ─── */
interface PasswordInputProps {
  id: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  show: boolean;
  onToggle: () => void;
  disabled?: boolean;
}

const PasswordInput = ({
  id,
  value,
  onChange,
  placeholder,
  show,
  onToggle,
  disabled,
}: PasswordInputProps) => (
  <div className="relative">
    <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none text-warmgray">
      <Lock className="w-5 h-5" />
    </span>
    <input
      id={id}
      type={show ? 'text' : 'password'}
      required
      minLength={8}
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className="w-full bg-white border border-warmgray-border rounded-lg py-3.5 pl-11 pr-12 text-base text-charcoal placeholder-warmgray focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 transition-all disabled:opacity-50"
    />
    <button
      type="button"
      onClick={onToggle}
      className="absolute inset-y-0 right-0 flex items-center pr-3.5 text-warmgray hover:text-charcoal transition-colors"
      tabIndex={-1}
    >
      {show ? <EyeOff className="w-4.5 h-4.5" /> : <Eye className="w-4.5 h-4.5" />}
    </button>
  </div>
);

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<'signup' | 'login'>('signup');
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [step, setStep] = useState<'signup-email' | 'signup-otp' | 'signup-password' | 'login'>('signup-email');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

  const resetForm = () => {
    setEmail('');
    setOtp('');
    setPassword('');
    setConfirmPassword('');
    setError('');
    setMessage('');
  };

  const switchMode = (newMode: 'signup' | 'login') => {
    setMode(newMode);
    resetForm();
    setStep(newMode === 'signup' ? 'signup-email' : 'login');
  };

  /* ─── Sign Up: Step 1 — Send OTP ─── */
  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) return;
    setLoading(true);
    setError('');
    setMessage('');

    try {
      const res = await fetch(`${apiUrl}/api/auth/request-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Failed to send OTP.');

      setMessage(
        data.dev_mode
          ? 'OTP sent! (Dev mode: check backend console logs)'
          : 'A 6-digit verification code has been sent to your email.'
      );
      setStep('signup-otp');
    } catch (err: any) {
      setError(err.message || 'An error occurred. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  /* ─── Sign Up: Step 2 — Verify OTP ─── */
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otp) return;
    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${apiUrl}/api/auth/verify-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, otp }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Invalid or expired OTP.');

      setMessage('Email verified! Please create your password.');
      setStep('signup-password');
    } catch (err: any) {
      setError(err.message || 'Verification failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  /* ─── Sign Up: Step 3 — Create Password & Register ─── */
  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password || !confirmPassword) return;

    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${apiUrl}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
        credentials: 'include',
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Registration failed.');

      localStorage.setItem('user_email', data.email);
      if (data.token) localStorage.setItem('auth_token', data.token);
      router.push('/');
    } catch (err: any) {
      setError(err.message || 'Registration failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  /* ─── Login: Email + Password ─── */
  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) return;
    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${apiUrl}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
        credentials: 'include',
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Login failed.');

      localStorage.setItem('user_email', data.email);
      if (data.token) localStorage.setItem('auth_token', data.token);
      router.push('/');
    } catch (err: any) {
      setError(err.message || 'Login failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };


  return (
    <div className="min-h-screen flex items-center justify-center bg-ivory p-4 font-sans">
      <div className="w-full max-w-md bg-white border border-warmgray-border rounded-xl shadow-lg p-8">

        {/* Logo + Title */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-navy text-white mb-4">
            <Scale className="w-7 h-7" />
          </div>
          <h1 className="text-2xl font-heading font-bold text-navy tracking-tight">
            IPC Finder
          </h1>
          <p className="text-sm text-warmgray mt-1">
            Personal Legal RAG Assistant
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="flex mb-6 border border-warmgray-border rounded-lg overflow-hidden">
          <button
            type="button"
            onClick={() => switchMode('signup')}
            className={`flex-1 py-2.5 text-sm font-semibold transition-colors ${
              mode === 'signup'
                ? 'bg-accent text-white'
                : 'bg-warmgray-light text-warmgray hover:text-charcoal'
            }`}
          >
            Sign Up
          </button>
          <button
            type="button"
            onClick={() => switchMode('login')}
            className={`flex-1 py-2.5 text-sm font-semibold transition-colors ${
              mode === 'login'
                ? 'bg-accent text-white'
                : 'bg-warmgray-light text-warmgray hover:text-charcoal'
            }`}
          >
            Login
          </button>
        </div>

        {/* Error Alert */}
        {error && (
          <div className="mb-5 p-4 rounded-lg bg-red-50 border border-red-200 text-muted_red text-sm flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Success Alert */}
        {message && (
          <div className="mb-5 p-4 rounded-lg bg-emerald-50 border border-emerald-200 text-sage text-sm flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 shrink-0" />
            <span>{message}</span>
          </div>
        )}

        {/* ─── SIGN UP FLOW ─── */}
        {mode === 'signup' && step === 'signup-email' && (
          <form onSubmit={handleSendOtp} className="space-y-5">
            <div>
              <label htmlFor="signup-email" className="block text-sm font-semibold text-charcoal mb-2">
                Email Address
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none text-warmgray">
                  <Mail className="w-5 h-5" />
                </span>
                <input
                  id="signup-email"
                  type="email"
                  required
                  placeholder="name@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={loading}
                  className="w-full bg-white border border-warmgray-border rounded-lg py-3.5 pl-11 pr-4 text-base text-charcoal placeholder-warmgray focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 transition-all disabled:opacity-50"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white font-semibold text-sm py-3.5 px-4 rounded-lg shadow-sm transition-all disabled:opacity-50 active:scale-[0.98]"
            >
              {loading ? 'Sending...' : 'Send Verification Code'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}

        {mode === 'signup' && step === 'signup-otp' && (
          <form onSubmit={handleVerifyOtp} className="space-y-5">
            <div>
              <label htmlFor="signup-otp" className="block text-sm font-semibold text-charcoal mb-2">
                One-Time Password
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none text-warmgray">
                  <KeyRound className="w-5 h-5" />
                </span>
                <input
                  id="signup-otp"
                  type="text"
                  required
                  maxLength={6}
                  placeholder="Enter 6-digit code"
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                  disabled={loading}
                  className="w-full bg-white border border-warmgray-border rounded-lg py-3.5 pl-11 pr-4 text-lg text-charcoal placeholder-warmgray tracking-[0.2em] font-mono text-center focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 transition-all disabled:opacity-50"
                />
              </div>
            </div>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => { setStep('signup-email'); setError(''); setMessage(''); }}
                disabled={loading}
                className="w-1/3 bg-warmgray-light hover:bg-gray-200 text-charcoal font-semibold text-sm py-3.5 rounded-lg border border-warmgray-border transition-all disabled:opacity-50"
              >
                Back
              </button>
              <button
                type="submit"
                disabled={loading}
                className="w-2/3 flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white font-semibold text-sm py-3.5 rounded-lg shadow-sm transition-all disabled:opacity-50 active:scale-[0.98]"
              >
                {loading ? 'Verifying...' : 'Verify Code'}
              </button>
            </div>
          </form>
        )}

        {mode === 'signup' && step === 'signup-password' && (
          <form onSubmit={handleRegister} className="space-y-5">
            <div>
              <label htmlFor="signup-password" className="block text-sm font-semibold text-charcoal mb-2">
                Create Password
              </label>
              <PasswordInput
                id="signup-password"
                value={password}
                onChange={setPassword}
                placeholder="Minimum 8 characters"
                show={showPassword}
                onToggle={() => setShowPassword(!showPassword)}
                disabled={loading}
              />
            </div>
            <div>
              <label htmlFor="signup-confirm" className="block text-sm font-semibold text-charcoal mb-2">
                Confirm Password
              </label>
              <PasswordInput
                id="signup-confirm"
                value={confirmPassword}
                onChange={setConfirmPassword}
                placeholder="Re-enter your password"
                show={showConfirm}
                onToggle={() => setShowConfirm(!showConfirm)}
                disabled={loading}
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white font-semibold text-sm py-3.5 px-4 rounded-lg shadow-sm transition-all disabled:opacity-50 active:scale-[0.98]"
            >
              {loading ? 'Creating Account...' : 'Create Account & Sign In'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}

        {/* ─── LOGIN FLOW ─── */}
        {mode === 'login' && (
          <form onSubmit={handleLogin} className="space-y-5">
            <div>
              <label htmlFor="login-email" className="block text-sm font-semibold text-charcoal mb-2">
                Email Address
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none text-warmgray">
                  <Mail className="w-5 h-5" />
                </span>
                <input
                  id="login-email"
                  type="email"
                  required
                  placeholder="name@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={loading}
                  className="w-full bg-white border border-warmgray-border rounded-lg py-3.5 pl-11 pr-4 text-base text-charcoal placeholder-warmgray focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 transition-all disabled:opacity-50"
                />
              </div>
            </div>
            <div>
              <label htmlFor="login-password" className="block text-sm font-semibold text-charcoal mb-2">
                Password
              </label>
              <PasswordInput
                id="login-password"
                value={password}
                onChange={setPassword}
                placeholder="Enter your password"
                show={showPassword}
                onToggle={() => setShowPassword(!showPassword)}
                disabled={loading}
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white font-semibold text-sm py-3.5 px-4 rounded-lg shadow-sm transition-all disabled:opacity-50 active:scale-[0.98]"
            >
              {loading ? 'Signing In...' : 'Sign In'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}

        {/* Footer hint */}
        <p className="text-center text-xs text-warmgray mt-6">
          {mode === 'signup'
            ? 'Already have an account? '
            : "Don't have an account? "}
          <button
            type="button"
            onClick={() => switchMode(mode === 'signup' ? 'login' : 'signup')}
            className="text-accent hover:text-accent-hover font-semibold underline underline-offset-2"
          >
            {mode === 'signup' ? 'Log in' : 'Sign up'}
          </button>
        </p>
      </div>
    </div>
  );
}

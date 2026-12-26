import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Eye, EyeOff, Leaf, LockKeyhole, Mail, MapPin, UserRound } from 'lucide-react';
import { Brand } from '../components/Layout.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export function AuthPage({ mode }) {
  const signup = mode === 'signup';
  const [form, setForm] = useState({ name: '', email: '', password: '', city: '', diet: 'veg', budget: '500' });
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const { signIn, signUp } = useAuth();
  const navigate = useNavigate();
  const change = (event) => setForm((value) => ({ ...value, [event.target.name]: event.target.value }));

  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      if (signup) await signUp({ name: form.name.trim(), email: form.email.trim(), password: form.password, city: form.city.trim(), diet: form.diet, budget: Number(form.budget), allergens: [] });
      else await signIn(form.email.trim(), form.password);
      navigate('/', { replace: true });
    } catch (cause) { setError(cause.message); }
    finally { setBusy(false); }
  }

  return <div className="auth-screen">
    <div className="auth-brand"><Brand /><span className="auth-brand-note">A little more thoughtful<br />about what’s for dinner.</span></div>
    <div className="auth-layout">
      <section className="auth-story"><span className="story-stamp"><Leaf size={15} /> YOUR TABLE, YOUR WAY</span><h1>Good food<br />finds <em>you.</em></h1><p>Tell the Genie what sounds good. It’ll find something that fits your taste, your table, and tonight.</p><div className="story-rule" /><div className="story-foot"><span>VEG · JAIN · EGG · NON-VEG</span><span>MADE FOR YOUR MOOD <i>✳</i></span></div></section>
      <section className="auth-card"><div className="eyebrow">{signup ? 'A FRESH START' : 'WELCOME BACK'}</div><h2>{signup ? 'Come on in.' : 'Good to see you.'}</h2><p className="auth-subtitle">{signup ? 'Set your table preferences. You can change them any time.' : 'Your next good meal is just a conversation away.'}</p>
        {error && <div className="form-error" role="alert">{error}</div>}
        <form onSubmit={submit} className="auth-form">
          {signup && <label className="field"><span>Your name</span><div className="input-wrap"><UserRound size={17} /><input autoComplete="name" name="name" value={form.name} onChange={change} required maxLength="120" placeholder="How should we greet you?" /></div></label>}
          <label className="field"><span>Email address</span><div className="input-wrap"><Mail size={17} /><input type="email" autoComplete="email" name="email" value={form.email} onChange={change} required placeholder="you@example.com" /></div></label>
          <label className="field"><span>Password</span><div className="input-wrap"><LockKeyhole size={17} /><input type={showPassword ? 'text' : 'password'} autoComplete={signup ? 'new-password' : 'current-password'} name="password" value={form.password} onChange={change} required minLength="10" maxLength="256" placeholder={signup ? 'At least 10 characters' : 'Your password'} /><button className="icon-button password-toggle" type="button" onClick={() => setShowPassword(!showPassword)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div></label>
          {signup && <div className="signup-grid">
            <label className="field"><span>Your city</span><div className="input-wrap"><MapPin size={17} /><input name="city" value={form.city} onChange={change} required maxLength="100" placeholder="Bengaluru" /></div></label>
            <label className="field"><span>Usual budget</span><div className="input-wrap"><span className="rupee-symbol">₹</span><input type="number" min="0" max="100000" step="1" name="budget" value={form.budget} onChange={change} /></div></label>
            <label className="field field-wide"><span>Dietary preference</span><select name="diet" value={form.diet} onChange={change}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
          </div>}
          <button className="button button-primary auth-submit" disabled={busy}>{busy ? 'One moment…' : signup ? 'Create your account' : 'Sign in'} <ArrowRight size={17} /></button>
        </form>
        <div className="auth-switch">{signup ? 'Already have a seat?' : 'New to Twiggy Genie?'} <Link to={signup ? '/login' : '/signup'}>{signup ? 'Sign in' : 'Make an account'}</Link></div>
        <div className="auth-security"><LockKeyhole size={13} /> Your password is sent securely to your Twiggy Genie backend.</div>
      </section>
    </div>
    <footer className="auth-footer"><span>© TWIGGY GENIE</span><span>GOOD FOOD, CONSIDERED.</span></footer>
  </div>;
}

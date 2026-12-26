import { useEffect, useState } from 'react';
import { ArrowLeft, Check, MapPin, Save, ShieldCheck, UserRound } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import { PageHeading, PageLoader, Toast } from '../components/Layout.jsx';

export function ProfilePage() {
  const { profile, refreshProfile, setProfile } = useAuth();
  const [form, setForm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    if (profile) setForm({ name: profile.name || '', email: profile.email || '', address: profile.address || '', city: profile.city || '', diet: profile.diet || 'veg', default_budget: String(profile.default_budget ?? 500), allergens: (profile.allergens || []).join(', ') });
  }, [profile]);
  if (!form) return <PageLoader label="Loading your preferences" />;
  const change = (event) => setForm((value) => ({ ...value, [event.target.name]: event.target.value }));

  async function save(event) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('');
    try {
      const update = { name: form.name.trim(), email: form.email.trim(), address: form.address.trim(), city: form.city.trim(), diet: form.diet, budget: Number(form.default_budget), allergens: form.allergens.split(',').map((item) => item.trim().toLowerCase()).filter(Boolean) };
      await api.updateProfile(update);
      const fresh = await refreshProfile(); setProfile(fresh); setNotice('Your preferences are saved and will guide every search and order.');
    } catch (cause) { setError(cause.message); }
    finally { setBusy(false); }
  }
  return <div className="content-page profile-page">
    <Link to="/" className="back-link"><ArrowLeft size={15} /> Back to the Genie</Link>
    <PageHeading eyebrow="MADE PERSONAL" title="Your taste, your rules." detail="These details help the Genie make thoughtful suggestions. The backend checks them again at checkout." />
    <Toast onClose={() => setError('')}>{error}</Toast>{notice && <Toast tone="success" onClose={() => setNotice('')}>{notice}</Toast>}
    <form className="profile-form panel-surface" onSubmit={save}>
      <section className="profile-section"><div className="profile-section-icon"><UserRound size={18} /></div><div className="profile-section-content"><span className="eyebrow">THE BASICS</span><h2>How to reach you</h2><div className="profile-fields profile-fields-two"><label className="field"><span>Name</span><input name="name" value={form.name} onChange={change} maxLength="120" required /></label><label className="field"><span>Email</span><input name="email" type="email" value={form.email} onChange={change} required /></label><label className="field"><span>City</span><input name="city" value={form.city} onChange={change} maxLength="100" required /></label><label className="field"><span>Usual budget (₹)</span><input name="default_budget" type="number" min="0" max="100000" value={form.default_budget} onChange={change} required /></label></div></div></section>
      <section className="profile-section"><div className="profile-section-icon"><MapPin size={18} /></div><div className="profile-section-content"><span className="eyebrow">THE DELIVERY</span><h2>Where should the good stuff go?</h2><label className="field"><span>Delivery address</span><textarea name="address" rows="2" maxLength="500" value={form.address} onChange={change} placeholder="Building, street and any useful directions" /></label></div></section>
      <section className="profile-section"><div className="profile-section-icon"><ShieldCheck size={18} /></div><div className="profile-section-content"><span className="eyebrow">YOUR FOOD BOUNDARIES</span><h2>Preferences the Genie remembers</h2><div className="profile-fields profile-fields-two"><label className="field"><span>Diet</span><select name="diet" value={form.diet} onChange={change}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label><label className="field"><span>Allergens to avoid</span><input name="allergens" value={form.allergens} onChange={change} placeholder="peanut, soy, milk" /><small>Separate each allergen with a comma.</small></label></div></div></section>
      <div className="profile-save-row"><span><Check size={15} /> The backend remains the final authority on food safety.</span><button className="button button-primary" disabled={busy}>{busy ? 'Saving…' : 'Save preferences'} <Save size={16} /></button></div>
    </form>
  </div>;
}

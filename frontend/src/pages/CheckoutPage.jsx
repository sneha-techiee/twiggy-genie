import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, Clock3, MapPin, ShieldCheck } from 'lucide-react';
import { api } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import { PageHeading, PageLoader, StatusPill, Toast } from '../components/Layout.jsx';

export function CheckoutPage() {
  const { profile } = useAuth();
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [restaurantName, setRestaurantName] = useState('');
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [stage, setStage] = useState('review');

  useEffect(() => {
    let live = true;
    async function load() {
      try {
        const current = await api.cart(); if (!live) return; setCart(current);
        if (current.restaurant_id) { const menu = await api.menu(current.restaurant_id); if (live) setRestaurantName(menu.restaurant?.name || current.restaurant_id); }
      } catch (cause) { if (live) setError(cause.message); }
    }
    load(); return () => { live = false; };
  }, []);

  async function getPreview() {
    setBusy(true); setError('');
    try {
      const next = await api.previewOrder();
      setPreview(next); setStage('preview');
    } catch (cause) { setError(cause.message); }
    finally { setBusy(false); }
  }

  async function approve(second = false) {
    setBusy(true); setError('');
    try {
      const approval = await api.confirmOrder({ confirmation_id: preview.confirmation_id, ...(second ? { second_confirmation: true } : {}) });
      if (approval.requires_second_confirmation) { setStage('second'); return; }
      if (second || stage === 'preview') { setStage('place'); await place(); }
    } catch (cause) { setError(cause.message); }
    finally { setBusy(false); }
  }

  async function place() {
    const result = await api.placeOrder({ confirmation_id: preview.confirmation_id });
    navigate(`/orders/${result.order_id}`, { replace: true, state: { justPlaced: true } });
  }

  if (!cart) return <PageLoader label="Gathering your order details" />;
  if (!cart.items?.length) return <div className="content-page"><PageHeading eyebrow="BEFORE THE GOOD PART" title="Your table is still empty." detail="Choose a dish first, then come back to review it." /><Link className="button button-primary" to="/">Find something good <ArrowRight size={16} /></Link></div>;
  const items = preview?.items || cart.items;
  const total = preview?.total ?? cart.total ?? cart.subtotal;
  return <div className="content-page checkout-page">
    <Link to="/" className="back-link"><ArrowLeft size={15} /> Back to the Genie</Link>
    <PageHeading eyebrow="A MOMENT TO REVIEW" title="Let’s get this right." detail="Your preview is checked against the live cart before anything is placed." />
    <Toast onClose={() => setError('')}>{error}</Toast>
    <div className="checkout-grid">
      <section className="checkout-main panel-surface">
        <div className="review-panel-heading"><div><span className="eyebrow">FROM ONE PLACE</span><h2>{restaurantName || cart.restaurant_id}</h2></div><StatusPill tone="success">Your cart</StatusPill></div>
        <div className="review-items">{items.map((item) => <article className="review-item" key={item.dish_id}><div><span className="review-quantity mono">{item.quantity}×</span><div><strong>{item.name}</strong><span className="review-item-meta">{item.veg_type ? item.veg_type.toUpperCase() : 'MENU ITEM'}</span></div></div><strong className="mono">₹{Number(item.line_total ?? item.unit_price * item.quantity).toFixed(2)}</strong></article>)}</div>
        <div className="checkout-total"><span>{preview ? 'Verified total' : 'Current subtotal'}</span><strong className="mono">₹{Number(total || 0).toFixed(2)}</strong></div>
        {preview?.eta_minutes != null && <div className="checkout-eta"><Clock3 size={16} /> Estimated delivery <strong className="mono">{preview.eta_minutes} min</strong><small>Backend estimate based on your saved delivery coordinates.</small></div>}
        {!preview && <button className="button button-primary checkout-preview-button" disabled={busy} onClick={getPreview}>{busy ? 'Checking your cart…' : 'Create order preview'} <ArrowRight size={16} /></button>}
        {preview && stage === 'preview' && <div className="confirm-box"><div className="confirm-icon"><ShieldCheck size={18} /></div><div><strong>Is this exactly what you want?</strong><p>This is the live backend preview. Confirming records your approval; the order is placed only after that approval is accepted.</p></div><button className="button button-primary" disabled={busy || !profile?.address} onClick={() => approve(false)}>{busy ? 'Recording…' : 'Yes, confirm this order'} <Check size={16} /></button></div>}
        {preview && stage === 'second' && <div className="confirm-box confirm-second"><div className="confirm-icon"><ShieldCheck size={18} /></div><div><span className="eyebrow">SECOND CONFIRMATION REQUIRED</span><strong>One more clear yes.</strong><p>This order is over ₹2,000. The backend accepted your first confirmation. Confirm again to continue to placement.</p></div><button className="button button-primary" disabled={busy || !profile?.address} onClick={() => approve(true)}>{busy ? 'Recording…' : 'I confirm a second time'} <Check size={16} /></button></div>}
        {preview && stage === 'place' && <div className="confirm-box"><div className="confirm-icon"><ShieldCheck size={18} /></div><div><strong>Your approval is recorded.</strong><p>Continue to place this exact order. The backend will validate the preview again.</p></div><button className="button button-primary" disabled={busy || !profile?.address} onClick={async () => { setBusy(true); setError(''); try { await place(); } catch (cause) { setError(cause.message); } finally { setBusy(false); } }}>{busy ? 'Placing?' : 'Place this order'} <ArrowRight size={16} /></button></div>}
        {!profile?.address && <div className="address-warning">Add a delivery address before confirming or placing this order. <Link to="/profile">Update address <ArrowRight size={13} /></Link></div>}
        {preview && stage === 'place' && <div className="confirm-box"><div className="confirm-icon"><ShieldCheck size={18} /></div><div><strong>Your approval is recorded.</strong><p>Continue to place this exact order. The backend will validate the preview again.</p></div><button className="button button-primary" disabled={busy || !profile?.address} onClick={async () => { setBusy(true); setError(''); try { await place(); } catch (cause) { setError(cause.message); } finally { setBusy(false); } }}>{busy ? 'Placing…' : 'Place this order'} <ArrowRight size={16} /></button></div>}
        {!profile?.address && <div className="address-warning">Add a delivery address before confirming or placing this order. <Link to="/profile">Update address <ArrowRight size={13} /></Link></div>}
      </section>
      <aside className="checkout-aside"><section className="delivery-card"><span className="eyebrow">DELIVER TO</span><div className="delivery-address"><MapPin size={17} /><div><strong>{profile?.name || 'Your name'}</strong><p>{profile?.address || 'No delivery address saved yet.'}</p><small>{profile?.city}</small></div></div>{!profile?.address && <Link to="/profile" className="inline-link">Add a delivery address <ArrowRight size={14} /></Link>}</section>
        <section className="safety-note"><ShieldCheck size={18} /><div><strong>Preferences rechecked</strong><p>Your diet, allergen list, menu prices and budget are validated again by the backend at preview and placement.</p></div></section>
        <p className="checkout-no-fees">No delivery or service charge is shown here unless the backend returns it.</p>
      </aside>
    </div>
  </div>;
}

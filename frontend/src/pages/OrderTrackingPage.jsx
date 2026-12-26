import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Clock3, MapPin, PackageCheck, RefreshCw, ShieldCheck, Truck } from 'lucide-react';
import { api } from '../api/client.js';
import { PageHeading, PageLoader, StatusPill, Toast } from '../components/Layout.jsx';

const STEPS = [
  { key: 'PLACED', label: 'Order placed', Icon: Check },
  { key: 'ACCEPTED', label: 'Accepted', Icon: PackageCheck },
  { key: 'PREPARING', label: 'Being prepared', Icon: Clock3 },
  { key: 'OUT_FOR_DELIVERY', label: 'On its way', Icon: Truck },
  { key: 'DELIVERED', label: 'Delivered', Icon: MapPin },
];

export function OrderTrackingPage() {
  const { orderId } = useParams();
  const [order, setOrder] = useState(null);
  const [busy, setBusy] = useState(false);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [error, setError] = useState('');
  const refresh = useCallback(async () => {
    try { setOrder(await api.order(orderId)); setError(''); }
    catch (cause) { setError(cause.message); }
  }, [orderId]);
  useEffect(() => { refresh(); const timer = window.setInterval(refresh, 12000); return () => window.clearInterval(timer); }, [refresh]);
  if (!order && error) return <div className="content-page"><Toast>{error}</Toast><Link to="/" className="button button-outline">Back to the Genie</Link></div>;
  if (!order) return <PageLoader label="Checking your order" />;
  const currentIndex = STEPS.findIndex((step) => step.key === order.status);
  const cancelled = order.status === 'CANCELLED';
  const final = order.status === 'DELIVERED' || cancelled;
  async function cancel() {
    if (!window.confirm('Cancel this order? The backend will confirm whether it is still eligible.')) return;
    setCancelBusy(true); setError('');
    try { await api.cancelOrder(orderId); await refresh(); }
    catch (cause) { setError(cause.message); }
    finally { setCancelBusy(false); }
  }
  return <div className="content-page tracking-page">
    <Link to="/" className="back-link"><ArrowLeft size={15} /> Back to the Genie</Link>
    <PageHeading eyebrow="YOUR ORDER, IN GOOD HANDS" title={cancelled ? 'Order cancelled.' : order.status === 'DELIVERED' ? 'A good meal, delivered.' : 'It’s on its way.'} detail="Order status is refreshed from your account every 12 seconds." action={<button className="button button-outline refresh-button" onClick={() => { setBusy(true); refresh().finally(() => setBusy(false)); }} disabled={busy}><RefreshCw size={15} className={busy ? 'spin' : ''} /> Refresh</button>} />
    <Toast onClose={() => setError('')}>{error}</Toast>
    <div className="tracking-grid"><section className="tracking-main panel-surface"><div className="tracking-order-head"><div><span className="eyebrow">ORDER REFERENCE</span><div className="order-id mono">{order.id}</div></div><StatusPill tone={cancelled ? 'warning' : order.status === 'DELIVERED' ? 'success' : 'neutral'}>{order.status.replaceAll('_', ' ')}</StatusPill></div>
      <div className={`status-timeline ${cancelled ? 'timeline-cancelled' : ''}`}>{cancelled ? <div className="timeline-cancel-message"><span className="timeline-node"><span>×</span></span><div><strong>Cancelled</strong><small>The backend has confirmed the cancellation.</small></div></div> : STEPS.map((step, index) => { const reached = index <= currentIndex; const active = index === currentIndex; return <div className={`timeline-step ${reached ? 'timeline-reached' : ''} ${active ? 'timeline-active' : ''}`} key={step.key}><span className="timeline-node"><step.Icon size={15} /></span><div><strong>{step.label}</strong>{active && <small>Current status from the backend</small>}</div></div>; })}</div>
      {!final && ['PLACED', 'ACCEPTED'].includes(order.status) && <button className="cancel-order-button" disabled={cancelBusy} onClick={cancel}>{cancelBusy ? 'Checking eligibility…' : 'Cancel this order'}</button>}
    </section><aside className="tracking-aside"><section className="delivery-card"><span className="eyebrow">ORDER SUMMARY</span><div className="tracking-summary-lines">{order.items?.map((item, index) => <div key={`${item.dish_name}-${index}`}><span>{item.quantity}× {item.dish_name}</span><strong className="mono">₹{(Number(item.unit_price) * item.quantity).toFixed(0)}</strong></div>)}</div><div className="tracking-total"><span>Total</span><strong className="mono">₹{Number(order.total_amount).toFixed(2)}</strong></div>{order.estimated_delivery_minutes != null && <div className="tracking-eta"><Clock3 size={15} /> Estimated delivery <b className="mono">{order.estimated_delivery_minutes} min</b></div>}</section><div className="safety-note"><ShieldCheck size={18} /><div><strong>Placed with your preferences</strong><p>This order is tied to the confirmation you approved.</p></div></div></aside></div>
  </div>;
}

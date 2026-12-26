import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Minus, Plus, ShoppingBag, Trash2, X } from 'lucide-react';
import { EmptyState } from './Layout.jsx';

export function CartPanel({ cart, restaurantName, onQuantity, onRemove, busy, onClose, mobile = false, onStartGroup }) {
  const [pendingDish, setPendingDish] = useState('');
  const run = async (fn, dishId, ...args) => { setPendingDish(dishId); try { await fn(dishId, ...args); } finally { setPendingDish(''); } };
  const items = cart?.items || [];
  return <>
    {mobile && <button className="drawer-scrim" onClick={onClose} aria-label="Close cart" />}
    <section className={`cart-panel ${mobile ? 'cart-mobile-open' : ''}`} aria-label="Your live cart">
      <div className="cart-heading"><div><span className="eyebrow">THE GOOD STUFF</span><h2>Your table <span className="cart-count">{items.reduce((n, item) => n + item.quantity, 0)}</span></h2></div>{mobile && <button className="icon-button" onClick={onClose} aria-label="Close cart"><X size={19} /></button>}</div>
      {restaurantName && items.length > 0 && <div className="cart-restaurant"><span className="restaurant-dot" />{restaurantName}</div>}
      {items.length === 0 ? <><EmptyState icon={ShoppingBag} title="A little room for something good." detail="Add a dish you love and it’ll show up here." />{onStartGroup&&<button className="button button-secondary cart-group-start" onClick={onStartGroup}>Start a group order</button>}</> : <div className="cart-items">
        {items.map((item) => <article className="cart-item" key={item.dish_id}>
          <span className={`dish-mark dish-mark-${item.veg_type === 'veg' ? 'veg' : item.veg_type === 'egg' ? 'egg' : 'nonveg'}`}><i /></span>
          <div className="cart-item-info"><strong>{item.name}</strong><span className="mono">₹{Number(item.unit_price).toFixed(0)} each</span><div className="quantity-row"><div className="quantity-stepper"><button aria-label={`Decrease ${item.name}`} disabled={busy || pendingDish === item.dish_id || item.quantity <= 1} onClick={() => run(onQuantity, item.dish_id, item.quantity - 1)}><Minus size={13} /></button><span className="mono">{item.quantity}</span><button aria-label={`Increase ${item.name}`} disabled={busy || pendingDish === item.dish_id} onClick={() => run(onQuantity, item.dish_id, item.quantity + 1)}><Plus size={13} /></button></div><button className="remove-item" disabled={busy || pendingDish === item.dish_id} onClick={() => run(onRemove, item.dish_id)}><Trash2 size={13} /><span>Remove</span></button></div></div>
          <strong className="cart-line-total mono">₹{Number(item.line_total).toFixed(0)}</strong>
        </article>)}
      </div>}
      {items.length > 0 && <div className="cart-summary"><div className="cart-total-line"><span>Subtotal</span><strong className="mono">₹{Number(cart.total ?? cart.subtotal).toFixed(2)}</strong></div><p>Delivery and any other charges are included only if returned by checkout.</p><Link className="button button-primary cart-checkout" to="/checkout" onClick={onClose}>Review this order <ArrowRight size={16} /></Link></div>}
    </section>
  </>;
}

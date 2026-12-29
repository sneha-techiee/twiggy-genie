import { ArrowUpRight, Clock3, MapPin, Star } from 'lucide-react';
import { StatusPill } from './Layout.jsx';

export function RestaurantCard({ restaurant, onSelect, photo }) {
  return <button className="restaurant-card" onClick={() => onSelect(restaurant)}>
    <div className="restaurant-art">{photo && <img src={photo} alt={`Food inspiration for ${restaurant.cuisine || 'this restaurant'}`} loading="lazy" onError={(event) => { event.currentTarget.hidden = true; }} />}<span className="restaurant-art-mark">{(restaurant.cuisine || 'F').slice(0, 1).toUpperCase()}</span><span className="restaurant-index">{restaurant.price_band ? '₹'.repeat(restaurant.price_band) : 'LOCAL TABLE'}</span></div>
    <div className="restaurant-card-body"><div className="restaurant-card-top"><div><h3>{restaurant.name}</h3><p>{restaurant.cuisine || 'Restaurant'} <span>·</span> {restaurant.city}</p></div><ArrowUpRight size={17} /></div>
      <div className="restaurant-meta">{restaurant.rating != null && <span><Star size={13} fill="currentColor" /> {Number(restaurant.rating).toFixed(1)}</span>}{restaurant.eta_minutes != null && <span><Clock3 size={13} /> {restaurant.eta_minutes} min</span>}<StatusPill tone={restaurant.is_open ? 'success' : 'warning'}>{restaurant.is_open ? 'Open now' : 'Closed'}</StatusPill></div>
    </div>
  </button>;
}

export function DishCard({ dish, onAdd, busy, restaurantOpen = true }) {
  const type = dish.veg_type === 'veg' ? 'VEG' : dish.veg_type === 'egg' ? 'EGG' : 'NON-VEG';
  return <article className={`dish-card ${dish.available_for_user === false ? 'dish-unavailable' : ''}`}>
    <span className={`dish-mark ${dish.veg_type === 'veg' ? 'dish-mark-veg' : dish.veg_type === 'egg' ? 'dish-mark-egg' : 'dish-mark-nonveg'}`} aria-label={type}><i /></span>
    <div className="dish-content"><div className="dish-title-row"><h4>{dish.name}</h4><strong className="mono">₹{Number(dish.price).toFixed(0)}</strong></div>
      <div className="dish-tags"><span>{type}</span>{dish.jain_friendly && <span>JAIN FRIENDLY</span>}{dish.spice_level != null && <span>{'🌶'.repeat(Math.max(0, Math.min(Number(dish.spice_level), 5))) || 'MILD'}</span>}{dish.prep_minutes != null && <span>{dish.prep_minutes} MIN PREP</span>}{dish.rating != null && <span>? {Number(dish.rating).toFixed(1)}</span>}</div>
      {dish.allergens?.length > 0 && <div className="dish-allergens">Contains {dish.allergens.join(', ')}</div>}
      {dish.available_for_user === false ? <div className="dish-blocked">Unavailable for your saved preferences</div> : <button className="button button-small button-outline" disabled={busy || !restaurantOpen} onClick={() => onAdd(dish)}>{busy ? 'Adding…' : restaurantOpen ? 'Add to table' : 'Restaurant closed'} {restaurantOpen && <span>+</span>}</button>}
    </div>
  </article>;
}

export function RestaurantMenu({ menu, onClose, onAdd, addingDish }) {
  if (!menu) return null;
  const restaurant = menu.restaurant;
  return <div className="modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <section className="menu-modal" role="dialog" aria-modal="true" aria-labelledby="menu-title">
      <button className="modal-close" onClick={onClose} aria-label="Close menu">×</button>
      <div className="menu-modal-art"><span>{restaurant.cuisine || 'FROM THE NEIGHBOURHOOD'}</span><h2 id="menu-title">{restaurant.name}</h2><p><MapPin size={14} /> {restaurant.city} <span>·</span> {restaurant.is_open ? 'Taking orders now' : 'Currently closed'}</p></div>
      <div className="menu-list">{menu.dishes?.length ? menu.dishes.map((dish) => <DishCard key={dish.id} dish={dish} onAdd={onAdd} busy={addingDish === dish.id} restaurantOpen={restaurant.is_open} />) : <p className="muted-copy">No dishes were returned for this menu.</p>}</div>
    </section>
  </div>;
}

import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Link } from 'react-router-dom';
import { Copy, Plus, LockKeyhole } from 'lucide-react';
import { api, getToken } from '../api/client.js';
import { RestaurantCard } from '../components/RestaurantCard.jsx';

export function GroupOrderPage() {
  const { inviteToken } = useParams();
  const [group,setGroup]=useState(null); const [name,setName]=useState(''); const [member,setMember]=useState(()=>sessionStorage.getItem(`twiggy.group.${inviteToken}`)||'');
  const [restaurants,setRestaurants]=useState([]); const [menu,setMenu]=useState(null); const [error,setError]=useState(''); const [busy,setBusy]=useState(false); const [copied,setCopied]=useState(false);
  async function refresh(){ try { setGroup(await api.group(inviteToken)); } catch(e){setError(e.message);} }
  useEffect(()=>{refresh();api.groupRestaurants(inviteToken).then(setRestaurants).catch(e=>setError(e.message));},[inviteToken]);
  async function join(e){e.preventDefault();setBusy(true);setError('');try{const out=await api.joinGroup({invite_token:inviteToken,name});setMember(out.member_token);sessionStorage.setItem(`twiggy.group.${inviteToken}`,out.member_token);setGroup(out.group);}catch(e){setError(e.message);}finally{setBusy(false);}}
  async function add(dish){setBusy(true);setError('');try{setGroup(await api.groupAdd(inviteToken,{member_token:member,dish_id:dish.id,quantity:1}));}catch(e){setError(e.message);}finally{setBusy(false);}}
  async function close(){setBusy(true);try{setGroup(await api.closeGroup(inviteToken));}catch(e){setError(e.message);}finally{setBusy(false);}}
  const share=async()=>{await navigator.clipboard.writeText(location.href);setCopied(true);setTimeout(()=>setCopied(false),1500);};
  return <main className="content-page group-page"><div className="page-heading"><div><span className="eyebrow">GOOD FOOD, TOGETHER</span><h1>Group order</h1><p>Everyone adds their own picks. The host reviews and checks out once.</p></div><button className="button button-secondary" onClick={share}><Copy size={15}/>{copied?'Copied':'Share link'}</button></div>
    {error&&<p role="alert" className="group-error">{error}</p>}
    {group&&<><div className="group-summary"><div><strong>{group.host_name||'Your group'}’s table</strong><span>{group.status==='open'?'Adding items':'Ordering closed'} · link expires {new Date(group.expires_at).toLocaleString()}</span></div><strong className="mono">₹{Number(group.total).toFixed(2)}</strong></div>
    {group.status==='open'&&!member&&<form className="group-join" onSubmit={join}><label htmlFor="join-name">Your name</label><input id="join-name" value={name} onChange={e=>setName(e.target.value)} maxLength="80" required placeholder="How should we label your picks?"/><button className="button button-primary" disabled={busy}>Join and choose food</button></form>}
    {member&&group.status==='open'&&<section><div className="eyebrow group-eyebrow">PICK A RESTAURANT</div>{group.restaurant_id?<div className="group-chosen">Restaurant selected. Browse the menu below.</div>:<div className="restaurant-grid">{restaurants.slice(0,6).map(r=><RestaurantCard key={r.id} restaurant={r} onSelect={async x=>{try{setMenu(await api.groupMenu(inviteToken,x.id));}catch(e){setError(e.message);}}}/>)}</div>}
      {menu&&<div className="group-menu"><h2>{menu.restaurant.name}</h2>{menu.dishes.filter(d=>d.available_for_group).map(d=><div className="group-dish" key={d.id}><span><strong>{d.name}</strong><small>₹{Number(d.price).toFixed(2)} · {d.veg_type}</small></span><button className="button button-secondary" disabled={busy} onClick={()=>add(d)}><Plus size={14}/> Add</button></div>)}</div>}
    </section>}
    <section className="group-summary group-contributions"><div><strong>What’s on the table</strong>{group.contributions?.map((c,i)=><span key={`${c.name}-${i}`}>{c.name}: {c.quantity} × {c.dish_name}</span>)}</div></section>
    {getToken()&&group.status==='open'&&<button className="button button-primary group-close" disabled={busy} onClick={close}><LockKeyhole size={15}/>Close ordering and review cart</button>}
    {group.status==='closed'&&<div className="group-note">Ordering is closed. The host can complete the existing confirmation checkout now. {getToken()&&<Link className="button button-primary" to="/checkout">Review order</Link>}</div>}</>}
  </main>;
}

import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowUp, ShoppingBasket, ChefHat, MapPin, Search, ShieldCheck, Sparkles, Mic, Volume2, Users, CloudSun } from 'lucide-react';
import { api } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import { CartPanel } from '../components/CartPanel.jsx';
import { DishCard, RestaurantCard, RestaurantMenu } from '../components/RestaurantCard.jsx';
import { EmptyState, StatusPill, Toast } from '../components/Layout.jsx';

const SUGGESTIONS = [
  { title: 'A little heat', prompt: 'Find something spicy and vegetarian under ₹300 that arrives in 30 minutes. No peanuts.' },
  { title: 'Comfort, please', prompt: 'I want a comforting vegetarian meal for dinner.' },
  { title: 'Jain friendly', prompt: 'Show me Jain-friendly food near me under my usual budget.' },
];
const FOOD_PHOTOS = [
  'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=960&q=82',
  'https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=960&q=82',
  'https://images.unsplash.com/photo-1540189549336-e6e99c3679fe?auto=format&fit=crop&w=960&q=82',
  'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=960&q=82',
  'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=960&q=82',
  'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=960&q=82',
];

function ChatBubble({ entry, onSpeak }) {
  return <article className={`chat-message chat-${entry.role}`}>
    <span className="chat-avatar">{entry.role === 'assistant' ? <Sparkles size={15} /> : 'Y'}</span>
    <div className="chat-message-inner"><div className="chat-message-label">{entry.role === 'assistant' ? 'TWIGGY GENIE' : 'YOU'} <span>{entry.time}</span></div>
      {entry.loading ? <div className="thinking-line"><i /><i /><i /><span>Thinking this through</span></div> : <><p>{entry.text}</p>{entry.role==='assistant'&&<button className="chat-speak" onClick={()=>onSpeak(entry.text)} aria-label="Read reply aloud"><Volume2 size={14}/> Listen</button>}</>}
      {entry.toolCalls > 0 && <div className="tool-receipt"><span className="online-dot" /> Backend returned {entry.toolCalls} {entry.toolCalls === 1 ? 'tool call' : 'tool calls'} for this reply</div>}
      {entry.orderId && <Link to={`/orders/${entry.orderId}`} className="order-receipt">Track your order <ArrowUp size={14} /></Link>}
    </div>
  </article>;
}

export function GeniePage() {
  const navigate=useNavigate();
  const { profile } = useAuth();
  const [messages, setMessages] = useState([{ id: 'hello', role: 'assistant', time: 'JUST NOW', text: `Hello${profile?.name ? `, ${profile.name.split(' ')[0]}` : ''}. What sounds good today? I’ll keep your ${profile?.diet || 'saved'} preferences in mind.` }]);
  const [conversationId, setConversationId] = useState(null);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [retryMessage, setRetryMessage] = useState('');
  const [cart, setCart] = useState(null);
  const [restaurantName, setRestaurantName] = useState('');
  const [restaurants, setRestaurants] = useState([]);
  const [query, setQuery] = useState('');
  const [menu, setMenu] = useState(null);
  const [addingDish, setAddingDish] = useState('');
  const [mobileCart, setMobileCart] = useState(false);
  const [exploreBusy, setExploreBusy] = useState(false);
  const [showExplore, setShowExplore] = useState(false);
  const [language,setLanguage]=useState('auto'); const [listening,setListening]=useState(false); const [weatherBusy,setWeatherBusy]=useState(false);
  const speechRef=useRef(null);
  const chatEnd = useRef(null);

  const refreshCart = useCallback(async () => {
    const fresh = await api.cart(); setCart(fresh);
    if (!fresh?.restaurant_id || !fresh.items?.length) { setRestaurantName(''); return fresh; }
    try { const result = await api.menu(fresh.restaurant_id); setRestaurantName(result.restaurant?.name || fresh.restaurant_id); } catch { setRestaurantName(fresh.restaurant_id); }
    return fresh;
  }, []);

  useEffect(() => { refreshCart().catch((cause) => setError(cause.message)); }, [refreshCart]);
  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages]);
  useEffect(() => { if (profile?.city && showExplore) loadRestaurants(); }, [profile?.city, showExplore]);

  async function loadRestaurants(cuisine = query) {
    setExploreBusy(true); setError('');
    try { setRestaurants(await api.restaurants({ cuisine: cuisine.trim(), open_now: true })); }
    catch (cause) { setError(cause.message); }
    finally { setExploreBusy(false); }
  }

  async function send(text = draft) {
    const message = text.trim(); if (!message || sending) return;
    setDraft(''); setError(''); setRetryMessage(''); setSending(true);
    setMessages((rows) => [...rows, { id: crypto.randomUUID(), role: 'user', time: 'JUST NOW', text: message }, { id: 'pending', role: 'assistant', loading: true }]);
    try {
      const result = await api.chat({ message, conversation_id: conversationId, language });
      if (result.conversation_id) setConversationId(result.conversation_id);
      setMessages((rows) => [...rows.filter((item) => item.id !== 'pending'), { id: crypto.randomUUID(), role: 'assistant', time: 'JUST NOW', text: result.reply, toolCalls: result.tool_calls || 0, orderId: result.order_result?.order_id }]);
      await refreshCart().catch(() => {});
    } catch (cause) {
      setMessages((rows) => [...rows.filter((item) => item.id !== 'pending'), { id: crypto.randomUUID(), role: 'assistant', time: 'JUST NOW', text: 'I couldn’t reach the ordering service for that. Check your connection, then try again.' }]);
      setError(cause.message); setRetryMessage(message);
    } finally { setSending(false); }
  }

  async function addDish(dish) {
    setAddingDish(dish.id); setError('');
    try { await api.addItem({ dish_id: dish.id, quantity: 1 }); await refreshCart(); setMenu(null); }
    catch (cause) { setError(cause.message); }
    finally { setAddingDish(''); }
  }

  async function quantity(dishId, next) {
    try { await api.updateItem(dishId, { quantity: next }); await refreshCart(); }
    catch (cause) { setError(cause.message); }
  }
  async function remove(dishId) {
    try { await api.removeItem(dishId); await refreshCart(); }
    catch (cause) { setError(cause.message); }
  }

  function speak(text){if(!('speechSynthesis'in window))return;window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.lang=language==='hinglish'?'hi-IN':'en-IN';window.speechSynthesis.speak(utterance);}
  function listen(){const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;if(!Recognition){setError('Speech input is not available in this browser. Try a recent Chrome or Edge browser.');return;}if(listening){speechRef.current?.stop();return;}const recognition=new Recognition();speechRef.current=recognition;recognition.lang=language==='hinglish'?'hi-IN':'en-IN';recognition.interimResults=false;recognition.maxAlternatives=1;recognition.onresult=e=>{const transcript=e.results?.[0]?.[0]?.transcript;if(transcript){setDraft(transcript);send(transcript);}};recognition.onerror=e=>setError(e.error==='not-allowed'?'Microphone permission was denied. You can still type your order.':'Speech input stopped. Please try again.');recognition.onend=()=>setListening(false);setListening(true);recognition.start();}
  async function startGroup(){try{const out=await api.createGroup({name:profile?.name||'Twiggy Genie host'});navigate(`/group/${out.invite_token}`);}catch(e){setError(e.message);}}
  async function suggestWeather(){setWeatherBusy(true);try{const hour=new Date().getHours();const period=hour<11?'morning':hour<16?'afternoon':hour<21?'evening':'late night';let condition='';if(navigator.geolocation){const pos=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,reject,{timeout:8000,maximumAge:300000}));const url=`https://api.open-meteo.com/v1/forecast?latitude=${pos.coords.latitude}&longitude=${pos.coords.longitude}&current=temperature_2m,precipitation,rain,weather_code&timezone=auto`;const response=await fetch(url);if(!response.ok)throw new Error('Weather service unavailable');const weather=await response.json();condition=` It is ${Math.round(weather.current.temperature_2m)}°C with weather code ${weather.current.weather_code} and ${weather.current.rain} mm rain.`;}await send(`Suggest a meal for the ${period}.${condition} Use my saved food preferences and budget. Explain the suggestion briefly.`);}catch{const hour=new Date().getHours();const period=hour<11?'morning':hour<16?'afternoon':hour<21?'evening':'late night';await send(`Suggest a meal that suits the ${period}, using my saved food preferences and budget.`);}finally{setWeatherBusy(false);}}

  const profileTags = [profile?.diet?.toUpperCase(), ...(profile?.allergens || []).map((a) => `NO ${a.toUpperCase()}`)].filter(Boolean);
  return <div className="genie-layout">
    <section className="conversation-column">
      <div className="conversation-head"><div><div className="eyebrow">YOUR PERSONAL FOOD COMPANION</div><h1>A good meal <em>starts here.</em></h1><div className="conversation-sub"><span><MapPin size={13} /> {profile?.city || 'Choose your city'}</span><span className="sub-divider">/</span><span><ShieldCheck size={14} /> {profileTags.join(' · ') || 'Preferences ready'}</span></div></div><button className="mobile-cart-trigger" onClick={() => setMobileCart(true)} aria-label="Open cart"><ShoppingBasket size={18} /><span>{cart?.items?.reduce((n, item) => n + item.quantity, 0) || 0}</span></button></div>
      <Toast onClose={() => setError('')}>{error}</Toast>
      <div className="conversation-scroll">
        <div className="chat-thread">{messages.map((entry) => <ChatBubble key={entry.id} entry={entry} onSpeak={speak} />)}<div ref={chatEnd} /></div>
        {messages.length <= 1 && <div className="suggestion-block"><div className="eyebrow">A FEW WAYS TO BEGIN</div><div className="suggestion-list">{SUGGESTIONS.map((item) => <button key={item.title} className="suggestion-card" onClick={() => send(item.prompt)} disabled={sending}><span className="suggestion-spark">✳</span><span><strong>{item.title}</strong><small>{item.prompt}</small></span><ArrowUp size={15} /></button>)}</div></div>}
      </div>
      {retryMessage && <div className="chat-retry-row"><span>The last message didn?t reach the backend.</span><button disabled={sending} onClick={() => send(retryMessage)}>Try again</button></div>}
      <div className="genie-tools"><button onClick={()=>setLanguage(x=>x==='auto'?'en':x==='en'?'hinglish':'auto')} className="mode-button" title="Choose how Genie replies">{language==='auto'?'Reply: Auto':language==='en'?'Reply: English':'Reply: Hinglish'}</button><button onClick={listen} className={`mode-button ${listening?'is-listening':''}`} aria-label="Speak your order"><Mic size={14}/>{listening?'Listening…':'Speak'}</button><button onClick={suggestWeather} className="mode-button" disabled={weatherBusy||sending}><CloudSun size={14}/>{weatherBusy?'Checking…':'Suggest for now'}</button></div>
      <form className="composer" onSubmit={(event) => { event.preventDefault(); send(); }}><label className="sr-only" htmlFor="genie-message">Ask the Genie</label><textarea id="genie-message" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Tell me what you’re in the mood for…" rows="1" maxLength="4000" onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send(); } }} /><button className="send-button" type="submit" disabled={sending || !draft.trim()} aria-label="Send message">{sending ? <span className="send-spinner" /> : <ArrowUp size={18} />}</button><span className="composer-note">Enter to send · Shift + Enter for a new line</span></form>
      <section className="discovery-section"><div className="discovery-heading"><div><span className="eyebrow">GOOD THINGS NEARBY</span><h2>From your neighbourhood</h2></div><button className="text-action" onClick={() => { setShowExplore((value) => !value); if (!showExplore) loadRestaurants(); }}>{showExplore ? 'Hide places' : 'Explore places'} <ArrowUp size={14} /></button></div>
        {showExplore && <div className="explore-content"><form className="restaurant-search" onSubmit={(event) => { event.preventDefault(); loadRestaurants(query); }}><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Try a cuisine, like South Indian" aria-label="Filter by cuisine" /><button disabled={exploreBusy}>{exploreBusy ? 'Looking…' : 'Search'}</button></form>
          {exploreBusy ? <div className="explore-loading"><span className="loader-dot" /> Checking restaurants near {profile?.city}…</div> : restaurants.length ? <div className="restaurant-grid">{restaurants.slice(0, 6).map((restaurant, index) => <RestaurantCard key={restaurant.id} restaurant={restaurant} photo={FOOD_PHOTOS[index % FOOD_PHOTOS.length]} onSelect={async (selected) => { try { setMenu(await api.menu(selected.id)); } catch (cause) { setError(cause.message); } }} />)}</div> : <EmptyState icon={ChefHat} title="No matching places came back." detail="Try another cuisine or check your saved city." />}
        </div>}
      </section>
      <div className="conversation-foot"><span><span className="online-dot" /> CONNECTED TO YOUR TASTE</span><button className="foot-group" onClick={startGroup}><Users size={13}/> Start a group order</button></div>
    </section>
    <aside className="cart-column"><CartPanel cart={cart} restaurantName={restaurantName} onQuantity={quantity} onRemove={remove} busy={false} onStartGroup={startGroup} /></aside>
    {mobileCart && <CartPanel mobile cart={cart} restaurantName={restaurantName} onQuantity={quantity} onRemove={remove} busy={false} onClose={() => setMobileCart(false)} />}
    <RestaurantMenu menu={menu} onClose={() => setMenu(null)} onAdd={addDish} addingDish={addingDish} />
  </div>;
}

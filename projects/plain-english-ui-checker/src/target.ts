import { Variant } from './types';

interface Look {
  nav: [string, string, string];
  add: string;
  search: string;
  submit: string;
  email: string;
  password: string;
  menu: boolean;
  tid: (k: string) => string | null;
  wrap: boolean;
}

const hash = (s: string) => 'x' + [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7).toString(36);

const LOOKS: Record<Variant, Look> = {
  original: { nav: ['Shop', 'Sign in', 'Cart'], add: 'Add to cart', search: 'Search', submit: 'Sign in', email: 'Email', password: 'Password', menu: false, tid: (k) => k, wrap: false },
  renamed: { nav: ['Shop', 'Log in', 'Basket'], add: 'Buy', search: 'Find', submit: 'Log in', email: 'E-mail address', password: 'Passcode', menu: false, tid: () => null, wrap: false },
  restructured: { nav: ['Shop', 'Sign in', 'Cart'], add: 'Add to cart', search: 'Search', submit: 'Sign in', email: 'Email', password: 'Password', menu: false, tid: (k) => hash(k), wrap: true },
  menu: { nav: ['Shop', 'Sign in', 'Cart'], add: 'Add to cart', search: 'Search', submit: 'Sign in', email: 'Email', password: 'Password', menu: true, tid: (k) => k, wrap: false },
};

export function targetHtml(variant: Variant): string {
  const L = LOOKS[variant];
  const t = (k: string) => {
    const v = L.tid(k);
    return v ? ` data-testid="${v}"` : '';
  };
  const cfg = JSON.stringify({ L: { ...L, tid: undefined }, tids: Object.fromEntries(['nav-shop', 'nav-signin', 'nav-cart', 'search-input', 'search-btn', 'login-email', 'login-password', 'login-submit', 'add-blue-mug', 'add-tea-tin', 'add-tea-strainer', 'add-notebook', 'menu-toggle'].map((k) => [k, L.tid(k)])) });
  const navBtns = `<button type="button"${t('nav-shop')} data-v="shop">${L.nav[0]}</button>
<button type="button"${t('nav-signin')} data-v="signin">${L.nav[1]}</button>
<button type="button"${t('nav-cart')} data-v="cart" id="cartbtn">${L.nav[2]} (<span id="cn">0</span>)</button>`;
  const nav = L.menu
    ? `<button type="button" id="mt"${t('menu-toggle')} aria-expanded="false" aria-controls="menu">Menu</button><div id="menu" hidden>${navBtns}</div>`
    : L.wrap
      ? `<div class="w1"><div class="w2">${navBtns}</div></div>`
      : navBtns;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Corner Shop</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{font:15px system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1b2430}
header{background:#1d3557;color:#fff;padding:12px 20px;display:flex;gap:16px;align-items:center}
header h1{font-size:18px;margin:0 12px 0 0}
nav{display:flex;gap:8px;align-items:center}
button,input{font:inherit}
button{background:#457b9d;color:#fff;border:0;border-radius:6px;padding:7px 12px;cursor:pointer}
header button{background:#2a4d77}
main{padding:20px;max-width:760px}
ul{list-style:none;padding:0;display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
li,article{background:#fff;border:1px solid #dde;border-radius:8px;padding:12px}
li h3,article h3{margin:0 0 4px;font-size:16px}
input{padding:7px;border:1px solid #99a;border-radius:6px;margin:4px 0 10px;display:block;width:260px}
label{display:block}
.row{display:flex;gap:8px;align-items:center;margin-bottom:12px}.row input{margin:0}
#menu{display:flex;gap:8px;margin-left:8px}#menu[hidden]{display:none}
.ok{color:#14803c;font-weight:600}.bad{color:#b3261e;font-weight:600}
</style></head><body>
<header><h1>Corner Shop</h1><nav>${nav}</nav></header>
<main id="view"></main>
<script>
const C=${cfg};const L=C.L;
const P=[['Blue Mug',12,'add-blue-mug'],['Tea Tin',8.5,'add-tea-tin'],['Tea Strainer',6,'add-tea-strainer'],['Notebook',5,'add-notebook']];
let cart=[],view='shop',q='',msg='';
const money=n=>'$'+n.toFixed(2);
const tid=k=>C.tids[k]?' data-testid="'+C.tids[k]+'"':'';
function card(p){const body='<h3>'+p[0]+'</h3><p>'+money(p[1])+'</p><button type="button"'+tid(p[2])+' data-add="'+p[0]+'">'+L.add+'</button>';
 return ${variant === 'restructured' ? "'<li><article><div>'+body+'</div></article></li>'" : "'<li>'+body+'</li>'"};}
function render(){
 document.getElementById('cn').textContent=cart.length;
 const v=document.getElementById('view');
 if(view==='shop'){const f=P.filter(p=>p[0].toLowerCase().includes(q.toLowerCase()));
  v.innerHTML='<form id="sf" class="row"><input aria-label="Search products"'+tid('search-input')+' value="'+q.replace(/"/g,'')+'"><button type="submit"'+tid('search-btn')+'>'+L.search+'</button></form><p id="count">'+f.length+' products</p><ul>'+f.map(card).join('')+'</ul>';
  document.getElementById('sf').onsubmit=e=>{e.preventDefault();q=e.target.querySelector('input').value;render();};
  v.querySelectorAll('[data-add]').forEach(b=>b.onclick=()=>{cart.push(P.find(p=>p[0]===b.dataset.add));render();});
 }else if(view==='cart'){const tot=cart.reduce((s,p)=>s+p[1],0);
  v.innerHTML='<h2>Your cart</h2>'+(cart.length?'<ul>'+cart.map(p=>'<li><h3>'+p[0]+'</h3><p>'+money(p[1])+'</p></li>').join('')+'</ul>':'<p>Your cart is empty.</p>')+'<p id="total">Total: '+money(tot)+'</p>';
 }else{
  v.innerHTML='<h2>'+L.nav[1]+'</h2><form id="lf"><label for="em">'+L.email+'</label><input id="em" type="text"'+tid('login-email')+'><label for="pw">'+L.password+'</label><input id="pw" type="password"'+tid('login-password')+'><button type="submit"'+tid('login-submit')+'>'+L.submit+'</button></form><p id="msg">'+msg+'</p>';
  document.getElementById('lf').onsubmit=e=>{e.preventDefault();const ok=document.getElementById('em').value==='demo@example.test'&&document.getElementById('pw').value==='demo123';msg=ok?'Welcome back, Demo':'Wrong email or password';document.getElementById('msg').className=ok?'ok':'bad';document.getElementById('msg').textContent=msg;};
 }}
document.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{view=b.dataset.v;msg='';render();});
const mt=document.getElementById('mt');if(mt)mt.onclick=()=>{const m=document.getElementById('menu');const o=m.hidden;m.hidden=!o;mt.setAttribute('aria-expanded',String(o));};
render();
</script></body></html>`;
}

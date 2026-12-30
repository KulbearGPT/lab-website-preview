{
const $=i=>document.getElementById(i);
const plain=t=>t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');

// Filters. Every row is already in the page; this only hides the ones that do not match.
const list=$('list');
if(list){
  const rows=[...list.querySelectorAll('.row')].map(el=>({el,text:plain(el.textContent)}));
  const q=$('q'),who=$('who'),chips=$('chips'),count=$('count'),word=count.dataset.word;
  let pick='';
  const run=()=>{
    const words=q?plain(q.value).split(/\s+/).filter(Boolean):[],w=who?who.value:'';let n=0;
    for(const {el,text} of rows){
      const ok=(!pick||el.dataset.pick===pick)&&(!w||el.dataset.who.split(' ').includes(w))&&words.every(x=>text.includes(x));
      el.hidden=!ok;n+=ok;
    }
    list.querySelectorAll('.yr').forEach(y=>y.hidden=!y.querySelector('.row:not([hidden])'));
    count.textContent=`${n} ${n===1?word:word+'s'} `;
    if(words.length||w||pick){const b=document.createElement('button');b.type='button';b.textContent='Clear filters';b.onclick=()=>{if(q)q.value='';if(who)who.value='';set('')};count.append(b)}
    $('none').hidden=n>0;
  };
  const set=v=>{pick=v;chips.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.value===v));run()};
  chips.addEventListener('click',e=>{const b=e.target.closest('button');if(b)set(b.value)});
  q?.addEventListener('input',run);who?.addEventListener('change',run);
  document.querySelector('.tools').hidden=false;
  const by=new URLSearchParams(location.search).get('author');
  if(who&&[...who.options].some(o=>o.value===by))who.value=by;
  run();
}

// Palettes, remembered per browser.
const pal=$('pal');
if(pal){
const P={blue:['Current blue','#032d86','#cfe0ff'],green:['Alberta green','#154734','#f2cd00'],violet:['Violet','#5a45c4','#ffc9e4'],viridis:['Viridis night','#2a0b3f','#fde725'],graphite:['Graphite','#1c1d1f','#ff5a1f']};
const set=k=>{document.documentElement.dataset.p=k;$('pal-'+k).checked=true;$('pname').textContent=P[k][0]};
$('sw').innerHTML=Object.entries(P).map(([k,[n,a,b]])=>`<label title="${n}"><input type="radio" name="pal" id="pal-${k}" value="${k}" aria-label="${n}"><i style="--a:${a};--b:${b}"></i></label>`).join('');
let saved;try{saved=localStorage.getItem('lab-palette')}catch{}
set(Object.hasOwn(P,saved||'')?saved:document.documentElement.dataset.p);
$('sw').addEventListener('change',e=>{set(e.target.value);try{localStorage.setItem('lab-palette',e.target.value)}catch{}});
pal.hidden=false;
}
}

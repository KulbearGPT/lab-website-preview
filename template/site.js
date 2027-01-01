{
const $=i=>document.getElementById(i);
const plain=t=>t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');

// Old Hugo navigation used fragments on the homepage. Keep Pages project prefixes.
if(document.querySelector('main > .hero')){
  const followSection=()=>{
    const route={'#posts':'news/','#people':'people/','#publications':'publications/','#talks':'journal-club/'}[location.hash];
    if(route)location.replace(new URL(route,location.href));
  };
  followSection();
  window.addEventListener('hashchange',followSection);
}

const gallery=$('lab-photos');
if(gallery){
  const slides=[...gallery.querySelectorAll('img')];
  const controls=gallery.querySelector('.photo-controls'),toggle=controls.querySelector('button');
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let current=0,playing=!motion.matches,timer;
  const dots=slides.map((slide,i)=>{
    const dot=document.createElement('button');
    dot.type='button';
    dot.setAttribute('aria-label',`Show photo ${i+1}: ${slide.alt}`);
    dot.onclick=()=>{show(i);play(false)};
    controls.append(dot);
    return dot;
  });
  function show(i){
    const next=slides[i];
    if(!next.complete||!next.naturalWidth)return;
    slides[current].setAttribute('aria-hidden','true');
    dots[current].removeAttribute('aria-current');
    next.removeAttribute('aria-hidden');
    dots[i].setAttribute('aria-current','true');
    current=i;
  }
  function play(on){
    playing=on;
    toggle.setAttribute('aria-label',on?'Pause slideshow':'Play slideshow');
    toggle.classList.toggle('paused',!on);
    clearInterval(timer);
    if(on&&!document.hidden)timer=setInterval(()=>{
      for(let offset=1;offset<slides.length;offset++){
        const i=(current+offset)%slides.length;
        if(slides[i].complete&&slides[i].naturalWidth){show(i);break}
      }
    },2500);
  }
  dots[0].setAttribute('aria-current','true');
  toggle.onclick=()=>play(!playing);
  document.addEventListener('visibilitychange',()=>play(playing));
  motion.addEventListener('change',()=>play(!motion.matches));
  controls.hidden=false;
  play(playing);
}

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
}

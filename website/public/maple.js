/* Bilingual, local-only catalogue. No maps service or visitor location needed. */
(() => {
  'use strict';
  const fr = document.documentElement.lang.startsWith('fr');
  const say = (en, french) => fr ? french : en;
  const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '');
  const areas = window.rentalAreas.map(source => {
    const city = say(source.city, source.fr);
    const region = say(source.province, source.province_fr);
    const url = (fr ? '/fr' : '') + source.path;
    const names = [source.fr,source.city,source.path,city+source.code].map(normalize);
    const provinces = [source.province,source.province_fr].map(normalize);
    return {city,region,url,names,provinces,code:source.code};
  });
  const codes = new Set(areas.map(place=>place.code.toLowerCase()));
  function score(place, search) {
    if (!search) return 1;
    if (place.names.includes(search)) return 0;
    if (codes.has(search)) return place.code.toLowerCase()===search ? 1 : Infinity;
    if (place.names.some(word => word.startsWith(search))) return 2;
    if (place.names.some(word => word.includes(search))) return 3;
    if (place.provinces.some(word => word.startsWith(search))) return 4;
    return Infinity;
  }

  function locationFinder(box) {
    const field = box.querySelector('input');
    const button = box.querySelector('.city-go');
    const list = box.querySelector('[role=listbox]');
    const status = box.querySelector('[role=status]');
    const collator = new Intl.Collator(document.documentElement.lang);
    let current = -1, results = [];
    const clearSelection = () => {
      current = -1;
      field.removeAttribute('aria-activedescendant');
    };
    function close() {
      list.hidden = true;
      field.setAttribute('aria-expanded','false');
      clearSelection();
      status.textContent = '';
      status.classList.remove('has-none');
    }
    function highlight(index) {
      if (!results.length) return;
      if (current >= 0) list.children[current].setAttribute('aria-selected','false');
      current = (index + results.length) % results.length;
      const option = list.children[current];
      option.setAttribute('aria-selected','true');
      field.setAttribute('aria-activedescendant',option.id);
      option.scrollIntoView({block:'nearest', behavior:'instant'});
    }
    function show() {
      const search = normalize(field.value);
      results = areas.filter(place=>Number.isFinite(score(place,search)))
        .sort((a,b)=>score(a,search)-score(b,search)||collator.compare(a.city,b.city));
      clearSelection();
      list.replaceChildren();
      results.forEach((place,i) => {
        const li = document.createElement('li');
        li.id = 'city-option-'+i;
        li.setAttribute('role','option');
        li.setAttribute('aria-selected','false');
        li.dataset.index = i;
        const name = document.createElement('strong');
        const province = document.createElement('span');
        name.textContent = place.city;
        province.textContent = place.region;
        li.append(name,province);
        list.append(li);
      });
      list.hidden = !results.length;
      field.setAttribute('aria-expanded',String(!list.hidden));
      status.textContent = results.length
        ? say(results.length===1?'1 city found':results.length+' cities found',
              results.length===1?'1 ville trouvée':results.length+' villes trouvées')
        : say('No match. Try another city or province.', 'Aucun résultat. Essayez une autre ville ou province.');
      status.classList.toggle('has-none',!results.length);
      list.scrollTop = 0;
      // Leave room for suggestions above the mobile dock and virtual keyboard.
      const height = window.visualViewport?.height || innerHeight;
      const gutter = innerWidth < 1024 ? 84 : 16;
      const available = height - gutter - 160;
      list.style.maxHeight = Math.max(96,Math.min(320,available))+'px';
      const target = results.length ? list : status;
      const overflow = target.getBoundingClientRect().bottom + gutter - height;
      if (overflow > 0) {
        const space = Math.max(0,field.getBoundingClientRect().top - 100);
        window.scrollBy({top:Math.min(space,overflow),behavior:'instant'});
      }
    }
    function go(index) {
      const place = results[index];
      if (!place) return;
      close();
      field.value = place.city;
      location.assign(place.url);
    }
    function submit() {
      if (current >= 0) return go(current);
      field.focus({preventScroll:true});
      show();
      if (results.length === 1 || (results.length && score(results[0],normalize(field.value))===0)) go(0);
      else if (normalize(field.value)) highlight(0);
    }
    field.addEventListener('click',show);
    field.addEventListener('input',show);
    field.addEventListener('keydown',e=>{
      if (e.isComposing) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (e.key === 'Tab') { close(); return; }
      if (e.key === 'Enter') { e.preventDefault();submit();return; }
      if (!['ArrowDown','ArrowUp'].includes(e.key)) return;
      e.preventDefault();
      if (list.hidden) show();
      highlight(e.key==='ArrowDown'?current+1:current<0?results.length-1:current-1);
    });
    list.addEventListener('mousedown',event=>event.preventDefault());
    list.addEventListener('click',e=>{
      const li=e.target.closest('li[data-index]');
      if (li) go(Number(li.dataset.index));
    });
    button.addEventListener('click',submit);
    document.addEventListener('pointerdown',e=>{if (!box.contains(e.target)) close()});
    document.addEventListener('focusin',e=>{if (!box.contains(e.target)) close()});
    window.addEventListener('pageshow',close);
    box.hidden=false;
  }

  function directory(bar) {
    const query=bar.querySelector('input');
    const reset=bar.querySelector('button');
    const status=bar.querySelector('[role=status]');
    const groups = [...bar.nextElementSibling.children].map(group=>{
      const items=[...group.querySelectorAll(':scope > .grid > div')].map(item=>{
        const path=item.querySelector('a')?.getAttribute('href');
        return {item,place:areas.find(a=>a.url===path)};
      });
      return {group,items};
    });
    if (!groups.length || groups.some(g=>!g.items.length||g.items.some(i=>!i.place))) return;
    function filter() {
      const term=normalize(query.value);
      let n=0;
      for (const {group,items} of groups) {
        for (const {item,place} of items) {
          item.hidden=!Number.isFinite(score(place,term));
          if (!item.hidden) n++;
        }
        group.hidden=items.every(i=>i.item.hidden);
      }
      reset.hidden=!query.value;
      status.textContent=n ? say(n===1?'1 city':n+' cities',n===1?'1 ville':n+' villes')
        : say('No matching cities.','Aucune ville trouvée.');
    }
    query.addEventListener('input',filter);
    reset.addEventListener('click',()=>{query.value='';filter();query.focus()});
    window.addEventListener('pageshow', filter);
    bar.hidden=false;
    filter();
  }

  function catalogue(filter) {
    const items=[...filter.nextElementSibling.querySelectorAll('[data-unit-types]')];
    const buttons=[...filter.querySelectorAll('[data-type]')];
    const status=filter.querySelector('[role=status]');
    function choose(button) {
      buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
      const kind=button.dataset.type;
      for (const item of items) item.hidden=kind!=='all'&&!item.dataset.unitTypes.split(' ').includes(kind);
      const n=items.filter(e=>!e.hidden).length;
      status.textContent=n===1?say('1 result','1 résultat'):say(n+' results',n+' résultats');
    }
    buttons.forEach(button=>button.addEventListener('click',()=>choose(button)));
    filter.hidden=false;
    choose(buttons[0]);
  }

  function media(section) {
    const film=section.querySelector('video');
    const trigger=section.querySelector('.hero-play');
    function toggle(playing) {
      trigger.firstElementChild.hidden=playing;
      trigger.lastElementChild.hidden=!playing;
      section.classList.toggle('playing',playing);
    }
    film.addEventListener('playing',()=>toggle(true));
    film.addEventListener('pause',()=>toggle(false));
    film.addEventListener('error',()=>{toggle(false);trigger.hidden=true});
    trigger.addEventListener('click',async()=>{
      if (!film.paused) return film.pause();
      try { film.muted=true; await film.play(); }
      catch {toggle(false);trigger.hidden=true}
    });
    trigger.hidden=false;
  }
  document.querySelectorAll('.local-finder').forEach(locationFinder);
  document.querySelectorAll('.area-filter').forEach(directory);
  document.querySelectorAll('.unit-filter').forEach(catalogue);
  document.querySelectorAll('.home-hero').forEach(media);
})();

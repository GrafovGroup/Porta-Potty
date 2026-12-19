/* Pass only public catalogue choices to the quote form. No storage or customer details. */
(() => {
  'use strict';
  const fr = document.documentElement.lang.startsWith('fr');
  const text = (en, french) => fr ? french : en;
  const units = new Map([
    ['standard', ['standard-portable-toilet', 'toilette-portative-standard', 'Standard portable toilet', 'Toilette standard']],
    ['deluxe', ['deluxe-flushable-unit', 'unite-luxe-chasse-eau', 'Deluxe flushable unit', 'Unité de luxe avec chasse']],
    ['accessible', ['wheelchair-accessible-unit', 'unite-accessible-fauteuil-roulant', 'Wheelchair-accessible unit', 'Toilette accessible']],
    ['trailer', ['luxury-restroom-trailer', 'remorque-toilettes-luxe', 'Luxury restroom trailer', 'Remorque de luxe']],
    ['construction', ['construction-portable-toilet', 'toilette-portative-chantier', 'Construction site toilet', 'Toilette de chantier']],
    ['heated', ['heated-winter-portable-toilet', 'toilette-portative-chauffee-hiver', 'Heated winter unit', 'Unité chauffée d’hiver']],
    ['handwash', ['hand-wash-station', 'station-lavage-mains', 'Hand-wash station', 'Station lave-mains']],
    ['event', ['event-portable-toilet', 'toilette-portative-evenementielle', 'Event portable toilet', 'Toilette événementielle']],
    ['septic', ['septic-pumping-service', 'service-pompage-septique', 'Septic pumping service', 'Pompage septique']]
  ]);
  const periods = new Map([
    ['day', text('1 day (event)', '1 jour (événement)')],
    ['weekend', text('Weekend (Fri–Sun)', 'Fin de semaine')],
    ['week', text('1 week', '1 semaine')],
    ['month', text('1 month', '1 mois')],
    ['multi-month', text('3+ months', '3 mois ou plus')]
  ]);
  // City names come only from the 48 public location pages. Never serialize a form field.
  const cities = new Map((window.rentalAreas || []).map(area => [
    area.path.slice(1), text(area.city, area.fr) + ', ' + area.code
  ]));
  const bySlug = new Map();
  for (const [token, [en, french]] of units) {
    bySlug.set(en, token);
    bySlug.set(french, token);
  }
  // Unambiguous service landing pages can preselect the same public products.
  for (const [unit, en, french] of [
    ['accessible', 'accessible-portable-toilet', 'toilette-portative-accessible'],
    ['construction', 'construction-toilet-rental', 'location-toilette-chantier'],
    ['event', 'event-portable-toilet-rental', 'location-toilette-portative-evenement'],
    ['heated', 'heated-portable-toilet-rental', 'location-toilette-portative-chauffee'],
    ['trailer', 'luxury-restroom-trailer-rental', 'location-remorque-toilettes-luxe'],
    ['trailer', 'restroom-trailer-rental', 'location-remorque-sanitaire'],
    ['handwash', 'portable-hand-wash-station-rental', 'location-station-lavage-mains']
  ]) {
    bySlug.set(en, unit);
    bySlug.set(french, unit);
  }

  const prefix = '#rental?';
  const valid = new Map([
    ['unit', key => units.has(key)],
    ['duration', key => periods.has(key)],
    ['quantity', key => /^(?:[1-9]|[1-4]\d|50)$/.test(key)],
    ['city', key => cities.has(key)],
    ['rush', key => key === '1'],
    ['remote', key => key === '1']
  ]);
  function encode(selection) {
    const values = new URLSearchParams();
    for (const [key, allowed] of valid) {
      if (selection[key] && allowed(selection[key])) values.set(key, selection[key]);
    }
    return values.toString() ? prefix + values.toString() : '';
  }
  function decode(hash) {
    if (!hash.startsWith(prefix) || hash.length > 140) return null;
    const data = Object.create(null);
    for (const [key, value] of new URLSearchParams(hash.slice(prefix.length))) {
      if (!valid.get(key)?.(value) || key in data) return null;
      data[key] = value;
    }
    return Object.keys(data).length ? data : null;
  }

  const suggestions = new Map([
    ['same-day-porta-potty-rental', {rush: '1'}],
    ['location-toilette-portative-jour-meme', {rush: '1'}],
    ['monthly-porta-potty-rental-cost', {duration: 'month'}],
    ['cout-mensuel-toilette-portative', {duration: 'month'}],
    ['porta-potty-rental-cost-per-day', {duration: 'day'}],
    ['cout-toilette-portative-par-jour', {duration: 'day'}]
  ]);
  function fromRoute(path) {
    const slug = path.replace(/^\/(?:fr\/)?/, '').replace(/\/$/, '');
    if (cities.has(slug)) return {city: slug};
    if (bySlug.has(slug)) return {unit: bySlug.get(slug)};
    if (suggestions.has(slug)) return suggestions.get(slug);
    const local = slug.match(/^locations\/([^/]+)\/([^/]+)-rental$/)
      || slug.match(/^emplacements\/([^/]+)\/location-([^/]+)$/);
    if (local && cities.has(local[1]) && bySlug.has(local[2])) {
      return {city: local[1], unit: bySlug.get(local[2])};
    }
    return {};
  }

  const calculator = document.querySelector('select[id$="-duration"]')?.form;
  let updated = false;
  if (calculator) {
    const mark = () => { updated = true; };
    calculator.addEventListener('change', mark);
    calculator.addEventListener('input', mark);
    calculator.addEventListener('reset', () => { updated = false; });
    // A full back navigation may restore control values without dispatching input.
    window.addEventListener('pageshow', () => {
      if (calculator.querySelector('option:checked:not([selected]), input:checked:not([checked])')) mark();
      const range = calculator.querySelector('input[type=range]');
      if (range.value !== range.defaultValue) mark();
    });
  }
  function fromCalculator() {
    const [rush, remote] = calculator.querySelectorAll('[type=checkbox]');
    return {
      unit: calculator.querySelector('select[id$="-unit"]').value,
      duration: calculator.querySelector('select[id$="-duration"]').value,
      quantity: calculator.querySelector('input[type=range]').value,
      rush: rush?.checked ? '1' : '',
      remote: remote?.checked ? '1' : ''
    };
  }

  const form = document.getElementById('quote-form');
  let selectionForLanguage;
  function showSelection(data) {
    const fieldset = document.getElementById('rental-template').content.firstElementChild.cloneNode(true);
    const unit = fieldset.querySelector('#rental-unit');
    const period = fieldset.querySelector('#rental-duration');
    const rush = fieldset.querySelector('#rental-rush');
    const remote = fieldset.querySelector('#rental-remote');
    const city = form.elements.namedItem('city');
    const quantity = form.elements.namedItem('quantity');

    // Display and submit localized values. Only fixed tokens may cross to the other language.
    function option(select, key, label, chosen) {
      const choice = new Option(label, label, false, chosen === key);
      choice.dataset.token = key;
      select.add(choice);
    }
    for (const [key, [, , en, french]] of units) option(unit, key, text(en, french), data.unit);
    for (const [key, label] of periods) option(period, key, label, data.duration);
    rush.checked = Boolean(data.rush);
    remote.checked = Boolean(data.remote);

    // Move the existing city and quantity controls, retaining validation, labels and one source of truth.
    const row = city.parentElement.parentElement;
    const originalPlace = document.createComment('city and quantity');
    row.before(originalPlace);
    fieldset.querySelector('.rental-details').append(row);
    form.prepend(fieldset);
    const suggested = new Map();
    function fill(field, key, value) {
      if (!value || field.value) return;
      field.value = value;
      suggested.set(field, [key, value]);
    }
    fill(city, data.city, cities.get(data.city));
    fill(quantity, data.quantity, data.quantity);
    function originalToken(field) {
      const pair = suggested.get(field);
      return pair && field.value === pair[1] ? pair[0] : '';
    }
    selectionForLanguage = () => ({
      unit: unit.selectedOptions[0]?.dataset.token,
      duration: period.selectedOptions[0]?.dataset.token,
      city: originalToken(city), quantity: originalToken(quantity),
      rush: rush.checked ? '1' : '', remote: remote.checked ? '1' : ''
    });
    fieldset.addEventListener('input', event => suggested.delete(event.target));
    // Keep city and quantity focusable for server-side validation in the base form.
    const remove = fieldset.querySelector('#rental-remove');
    const observer = new MutationObserver(() => {
      const busy = form.getAttribute('aria-busy') === 'true';
      for (const control of [unit, period, rush, remote, remove]) control.disabled = busy;
    });
    observer.observe(form, {attributes: true, attributeFilter: ['aria-busy']});

    remove.addEventListener('click', () => {
      if (remove.disabled) return;
      observer.disconnect();
      selectionForLanguage = null;
      for (const field of [city, quantity]) {
        if (originalToken(field)) field.value = '';
      }
      originalPlace.replaceWith(row);
      fieldset.remove();
      form.dispatchEvent(new Event('input', {bubbles: true}));
      form.elements.namedItem('name').focus();
    });
    // Show the handoff immediately below the fixed header, including on phones.
    fieldset.focus({preventScroll: true});
    fieldset.scrollIntoView({block: 'start', behavior: 'instant'});
  }
  if (form && location.hash.startsWith(prefix)) {
    const data = decode(location.hash);
    history.replaceState(history.state, '', location.pathname + location.search);
    if (data) showSelection(data);
  }

  function handoff(event) {
    if (event.defaultPrevented || (event.type === 'auxclick' && event.button !== 1)) return;
    const link = event.target.closest('a[href]');
    if (!link || link.hasAttribute('download')) return;
    const href = link.getAttribute('href');
    if (href !== '/contact' && href !== '/fr/contact') return;
    if (form && href === location.pathname.replace(/\/$/, '')) {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const target = form.hidden ? document.getElementById('quote-status')
        : document.getElementById('rental-selection') || form.elements.namedItem('name');
      target.focus({preventScroll: true});
      target.scrollIntoView({block: 'start'});
      return;
    }
    let data;
    if (form) {
      if (!selectionForLanguage || form.hidden) return;
      data = selectionForLanguage();
    } else if (calculator && (calculator.contains(link) || updated)) {
      data = fromCalculator();
    } else {
      data = fromRoute(location.pathname);
    }
    const fragment = encode(data);
    if (!fragment) return;
    // Let the browser handle keyboard activation, modifier clicks and new tabs normally.
    // The original anchor remains a canonical path outside this navigation event.
    link.setAttribute('href', href + fragment);
    window.setTimeout(() => link.setAttribute('href', href), 0);
  }
  document.addEventListener('click', handoff, true);
  document.addEventListener('auxclick', handoff, true);
})();

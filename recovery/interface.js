/* Recreated from the observed interface. No network requests or storage. */
(() => {
  'use strict';
  const fr = document.documentElement.lang.startsWith('fr');
  const i18n = (english, french) => fr ? french : english;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const node = (tag, classes, text) => {
    const element = document.createElement(tag);
    element.className = classes;
    if (text) element.textContent = text;
    return element;
  };
  const expand = (element, show) => {
    element.hidden = !show;
    if (show && !reduced.matches) element.animate([
      {height: '0', opacity: 0}, {height: element.scrollHeight + 'px', opacity: 1}
    ], {duration: 300, easing: 'ease-out'});
  };

  // Shared navigation and language destinations are sourced from the HTML templates.
  function navigation(header) {
    const row = header.querySelector('nav > div');
    const [brand, links, actions, toggle] = row.children;
    const [logo, phone] = brand.children;
    const [language, quote] = actions.children;
    const groups = [...links.querySelectorAll('.dropdown')];
    const closeOthers = opened => {
      for (const group of groups) {
        const open = opened === group;
        const menu = group.querySelector('[role=menu]');
        for (const control of group.querySelectorAll('[aria-expanded]')) {
          control.setAttribute('aria-expanded', String(open));
        }
        group.querySelector('button svg').classList.toggle('rotate-180', open);
        for (const cls of ['opacity-0', 'invisible', 'pointer-events-none']) menu.classList.toggle(cls, !open);
        for (const cls of ['opacity-100', 'visible', 'pointer-events-auto']) menu.classList.toggle(cls, open);
      }
    };
    for (const group of groups) {
      const control = group.querySelector('button');
      group.addEventListener('mouseenter', () => closeOthers(group));
      group.addEventListener('mouseleave', () => closeOthers(null));
      group.addEventListener('focusout', e => {
        if (!group.contains(e.relatedTarget)) closeOthers(null);
      });
      control.addEventListener('click', e => {
        const active = control.getAttribute('aria-expanded') === 'true';
        closeOthers(!e.detail && active ? null : group);
      });
      group.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
          closeOthers(null);
          control.focus();
        }
      });
    }

    const clone = (source, classes, text) => {
      const link = source.cloneNode(true);
      link.className = classes;
      if (text) link.textContent = text;
      if (link.querySelector('svg')) link.querySelector('svg').setAttribute('class', 'lucide lucide-phone w-4 h-4');
      return link;
    };

    const mobile = node('div', 'lg:hidden bg-white border-t border-gray-100 shadow-xl overflow-hidden');
    mobile.id = 'mobile-menu';
    mobile.hidden = true;
    const inner = node('div', 'px-4 py-4 space-y-1');
    for (const item of links.children) {
      const source = item.matches('a') ? item : item.querySelector('a');
      const link = node('a', 'block px-4 py-3 rounded-lg text-gray-800 font-medium hover:bg-[#1B5E20]/5 hover:text-[#1B5E20] transition-colors', source.textContent);
      link.href = source.getAttribute('href');
      const wrap = node('div', '');
      wrap.append(link);
      inner.append(wrap);
    }
    const bottom = node('div', 'pt-3 border-t border-gray-100 space-y-3');
    const call = clone(phone, 'flex items-center gap-2 px-4 py-2 text-gray-800 font-medium');
    call.querySelector('svg').classList.add('text-[#1B5E20]');
    bottom.append(
      clone(language, 'block px-4 py-2 text-[#1B5E20] font-semibold', i18n('Français', 'English')),
      call, clone(quote, 'block mx-4 py-3 bg-[#FF8F00] text-white text-center rounded-xl font-bold')
    );
    inner.append(bottom);
    mobile.append(inner);
    const burger = toggle.innerHTML;
    const cross = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="lucide lucide-x w-6 h-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
    function mobileOpen(open) {
      document.body.style.overflow = open ? 'hidden' : '';
      toggle.setAttribute('aria-expanded', String(open));
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      toggle.innerHTML = open ? cross : burger;
      if (open) header.append(mobile);
      expand(mobile, open);
      if (!open) mobile.remove();
      if (open && !reduced.matches) {
        [...inner.children].slice(0, -1).forEach((child, i) => child.animate(
          [{opacity: 0, transform: 'translateX(-20px)'}, {opacity: 1, transform: 'none'}],
          {duration: 300, delay: i * 50, easing: 'ease-out', fill: 'backwards'}
        ));
      }
    }
    toggle.addEventListener('click', () => mobileOpen(mobile.hidden));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !mobile.hidden) {
        mobileOpen(false);
        toggle.focus();
      }
    });
    mobile.addEventListener('click', e => {
      if (e.target.closest('a')) mobileOpen(false);
    });
    window.addEventListener('resize', () => {
      if (!mobile.hidden && !toggle.offsetWidth) mobileOpen(false);
    });

    const dock = node('div', 'fixed bottom-0 left-0 right-0 z-40 lg:hidden');
    const bar = node('div', 'bg-white border-t border-gray-200 shadow-[0_-4px_20px_rgba(0,0,0,0.1)] px-4 py-3 flex items-center gap-3');
    const flex = 'flex-1 flex items-center justify-center gap-2 py-3 text-white rounded-xl font-bold text-sm transition-colors ';
    const callNow = clone(phone, flex + 'bg-[#1B5E20] hover:bg-[#0D3B13]');
    callNow.lastChild.textContent = i18n('Call Now', 'Appeler');
    const free = clone(quote, flex + 'bg-[#FF8F00] hover:bg-[#E65100]', i18n('Free Quote', 'Soumission'));
    free.insertAdjacentHTML('afterbegin', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-message-square w-4 h-4" aria-hidden="true"><path d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"/></svg>');
    bar.append(callNow, free);
    dock.append(bar);

    let scrolled = false;
    const logoSvg = logo.querySelector('svg');
    const light = logoSvg.innerHTML;
    const dark = light
      .replace('rgba(255,255,255,0.85)', '#1B5E20').replace('rgba(255,255,255,0.7)', '#145218')
      .replace('rx="1.5" fill="#1B5E20"', 'rx="1.5" fill="#E8F5E9"')
      .replaceAll('#2E7D32', '#C8E6C9').replace('rgba(0,0,0,0.3)', '#0D3B13')
      .replaceAll('rgba(255,255,255,0.7)', '#E8F5E9').replace('rgba(255,255,255,0.6)', '#FAFAFA')
      .replace('rgba(255,255,255,0.3)', '#E0E0E0').replace('rgba(255,255,255,0.4)', '#0D3B13');
    const hero = document.querySelector('video')?.parentElement;
    function update() {
      const y = Math.max(0, scrollY);
      if ((y > 20) !== scrolled) {
        scrolled = !scrolled;
        header.classList.toggle('scrolled', scrolled);
        logoSvg.innerHTML = scrolled ? dark : light;
      }
      if (y > 600 && !dock.isConnected) document.body.append(dock);
      if (y <= 600 && dock.isConnected) dock.remove();
      if (hero && !reduced.matches) {
        hero.style.transform = 'translateY(' + Math.min(y * 0.25, 150) + 'px)';
        hero.lastElementChild.style.opacity = String(Math.min(0.55 + y * 0.00075, 0.85));
      }
    }
    window.addEventListener('scroll', update, {passive: true});
    update();
  }

  // Day low, day high, month low, month high in CAD.
  const prices = {
    standard: [75, 175, 125, 200], deluxe: [150, 275, 250, 450],
    accessible: [125, 250, 200, 350], heated: [200, 325, 300, 500],
    trailer: [800, 2500, 1500, 3000], handwash: [60, 150, 75, 200]
  };
  const money = n => fr ? Math.round(n).toLocaleString('fr-CA') + ' $' : '$' + Math.round(n).toLocaleString('en-CA');
  function calculator(form) {
    const [unit, duration] = form.querySelectorAll('select');
    const count = form.querySelector('[type=range]');
    const [rush, remote] = form.querySelectorAll('[type=checkbox]');
    const output = form.querySelector('.text-4xl');
    output.setAttribute('aria-live', 'polite');
    const label = count.previousElementSibling;
    const badge = node('span', 'ml-2 inline-flex items-center gap-1 text-xs font-normal text-[#1B5E20]', i18n('10–15% volume discount', 'remise 10–15 %'));
    badge.insertAdjacentHTML('afterbegin', '<svg viewBox="0 0 24 24" class="lucide lucide-check w-3 h-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>');
    function price() {
      const n = Number(count.value);
      const [dayMin, dayMax, monthMin, monthMax] = prices[unit.value];
      let [low, high] = {
        day: [dayMin, dayMax], weekend: [dayMin * 1.4, dayMax * 1.6],
        week: [dayMin * 1.7, dayMax * 2], month: [monthMin, monthMax],
        'multi-month': [monthMin * 0.85 * 3, monthMax * 0.9 * 3]
      }[duration.value];
      low *= n;
      high *= n;
      if (n >= 5) { low *= 0.85; high *= 0.9; }
      if (n >= 20) { low *= 0.92; high *= 0.92; }
      if (rush.checked) { low += 50 * n; high += 100 * n; }
      if (remote.checked) { low += 50 * n; high += 200 * n; }
      label.querySelector('span').textContent = n;
      if (n >= 5) label.append(badge);
      else badge.remove();
      output.textContent = money(low) + ' – ' + money(high);
    }
    form.addEventListener('input', price);
    form.addEventListener('change', price);
    window.addEventListener('pageshow', price);
    price();
  }

  // Preserve client-side validation. Never send or persist any form fields.
  function normalPhone(value) {
    const raw = value.replace(/[^\d+]/g, '');
    const digits = raw.replace(/\+/g, '');
    if (raw.startsWith('+')) return digits.length >= 8 && digits.length <= 15 ? '+' + digits : null;
    if (digits.length === 10) return '+1' + digits;
    if (digits.length === 11 && digits.startsWith('1')) return '+' + digits;
    return null;
  }
  function validate(form) {
    const value = name => form.elements.namedItem(name).value.trim();
    const errors = {
      name: !value('name') && i18n('Please enter your name.', 'Veuillez entrer votre nom.'),
      phone: !normalPhone(value('phone')) && i18n('Please enter a valid phone number.', 'Veuillez entrer un numéro de téléphone valide.'),
      email: !value('email') ? i18n('Please enter your email.', 'Veuillez entrer votre courriel.') :
        !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value('email')) && i18n('Please enter a valid email address.', 'Veuillez entrer un courriel valide.'),
      city: !value('city') && i18n('Please enter the city or location.', 'Veuillez entrer la ville ou le lieu.'),
      message: value('message').length < 10 && i18n('Please tell us a little about your project (at least 10 characters).', 'Décrivez brièvement votre projet (au moins 10 caractères).')
    };
    form.querySelectorAll('[role=alert], [role=status]').forEach(e => e.remove());
    let first;
    for (const [name, message] of Object.entries(errors)) {
      const field = form.elements.namedItem(name);
      field.removeAttribute('aria-invalid');
      field.removeAttribute('aria-describedby');
      if (!message) continue;
      const error = node('p', 'mt-1 text-sm text-red-600', message);
      error.id = 'contact-' + name + '-error';
      error.setAttribute('role', 'alert');
      field.after(error);
      field.setAttribute('aria-invalid', 'true');
      field.setAttribute('aria-describedby', error.id);
      first ||= field;
    }
    if (first) return first.focus();
    const status = node('p', 'text-sm font-semibold text-[#1B5E20]', i18n(
      'Offline preview. Validation passed. No request was sent or saved.',
      'Aperçu hors ligne. Validation réussie. Aucune demande envoyée ni enregistrée.'
    ));
    status.setAttribute('role', 'status');
    form.append(status);
    status.scrollIntoView({block: 'nearest'});
  }
  document.addEventListener('submit', event => {
    event.preventDefault();
    if (event.target.querySelector('#contact-name')) validate(event.target);
  }, true);
  document.querySelectorAll('form').forEach(form => {
    if (form.querySelector('select[id$="-duration"]')) calculator(form);
    else form.addEventListener('input', ({target}) => {
      form.querySelector('[role=status]')?.remove();
      if (target.getAttribute('aria-invalid') !== 'true') return;
      document.getElementById(target.getAttribute('aria-describedby'))?.remove();
      target.removeAttribute('aria-invalid');
      target.removeAttribute('aria-describedby');
    });
  });

  const header = document.querySelector('header.fixed');
  if (header) navigation(header);
  document.querySelectorAll('.faq-answer').forEach(answer => {
    const button = answer.previousElementSibling;
    button.setAttribute('aria-controls', answer.id);
    button.setAttribute('aria-expanded', 'false');
    button.addEventListener('click', () => {
      const open = answer.hidden;
      button.setAttribute('aria-expanded', String(open));
      expand(answer, open);
    });
  });

  // Keep content visible with scripting disabled. Approximate the original
  // viewport-triggered entrances and two-second home counters using native APIs.
  const values = [49, 9, 24, 98];
  const seen = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const element = entry.target;
      seen.unobserve(element);
      if (reduced.matches) continue;
      if (element.dataset.reveal) {
        element.animate([{opacity: 0, transform: element.dataset.reveal}, {opacity: 1, transform: 'none'}],
          {duration: 500, easing: 'ease-out'});
      } else {
        const final = Number(element.dataset.count);
        const start = performance.now();
        function tick(now) {
          const progress = Math.max(0, Math.min(1, (now - start) / 2000));
          element.textContent = Math.floor(final * progress) + element.dataset.suffix;
          if (progress < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
      }
    }
  });
  document.querySelectorAll('[data-reveal]').forEach(e => seen.observe(e));
  document.querySelectorAll('span.tabular-nums').forEach((e, i) => {
    e.dataset.count = values[i];
    e.dataset.suffix = e.textContent.slice(1);
    e.textContent = values[i] + e.dataset.suffix;
    seen.observe(e);
  });
})();

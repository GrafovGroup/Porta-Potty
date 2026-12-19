/* Local interface controls and the bilingual Formspree quote form. */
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
    const [, phone] = brand.children;
    const [language, quote] = actions.children;
    // Each category name stays a link. Its adjacent button controls the submenu.
    const groups = [...links.querySelectorAll('.dropdown')];
    let current = null;
    let hoverTimer;
    let explicit = false;
    function showGroup(group, activated = false) {
      clearTimeout(hoverTimer);
      explicit = activated;
      current = group;
      for (const item of groups) {
        const open = item === group;
        const menu = item.querySelector('[role=menu]');
        item.querySelector('button').setAttribute('aria-expanded', String(open));
        item.querySelector('button svg').classList.toggle('rotate-180', open);
        menu.inert = !open;
        if (!open) menu.firstElementChild.scrollTop = 0;
        for (const cls of ['opacity-0', 'invisible', 'pointer-events-none']) menu.classList.toggle(cls, !open);
        for (const cls of ['opacity-100', 'visible', 'pointer-events-auto']) menu.classList.toggle(cls, open);
      }
    }
    for (const group of groups) {
      const control = group.querySelector('button');
      const category = group.querySelector('a');
      const menu = group.querySelector('[role=menu]');
      const items = [...menu.querySelectorAll('a')];
      category.removeAttribute('aria-haspopup');
      category.removeAttribute('aria-expanded');
      control.setAttribute('aria-haspopup', 'menu');
      menu.setAttribute('aria-label', category.textContent);
      menu.inert = true;
      for (const link of items) {
        link.setAttribute('role', 'menuitem');
        link.tabIndex = -1;
      }
      // Allow diagonal travel into the panel, even across an adjacent trigger.
      group.addEventListener('pointerenter', event => {
        if (event.pointerType !== 'mouse') return;
        clearTimeout(hoverTimer);
        if (current === group || current?.querySelector('[role=menu] :focus')) return;
        if (!current) showGroup(group);
        else hoverTimer = setTimeout(() => showGroup(group), 180);
      });
      group.addEventListener('pointerleave', event => {
        if (event.pointerType !== 'mouse') return;
        clearTimeout(hoverTimer);
        hoverTimer = setTimeout(() => {
          if (!current?.querySelector('[role=menu] :focus')) showGroup(null);
        }, 220);
      });
      control.addEventListener('click', event => {
        if (current === group && explicit) return showGroup(null);
        showGroup(group, true);
        if (!event.detail) items[0].focus();
      });
      group.addEventListener('keydown', event => {
        const index = items.indexOf(event.target);
        let target;
        if (event.key === 'ArrowDown') target = (index + 1) % items.length;
        else if (event.key === 'ArrowUp') target = (index <= 0 ? items.length : index) - 1;
        else if (index >= 0 && event.key === 'Home') target = 0;
        else if (index >= 0 && event.key === 'End') target = items.length - 1;
        else if (index >= 0 && event.key === ' ') {
          event.preventDefault();
          event.target.click();
          return;
        } else return;
        event.preventDefault();
        showGroup(group, true);
        items[target].focus();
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
    mobile.setAttribute('role', 'navigation');
    mobile.setAttribute('aria-label', i18n('Mobile menu', 'Menu mobile'));
    header.append(mobile);
    const inner = node('div', 'px-4 py-4 space-y-1');
    let section = null;
    function showSection(next) {
      if (section === next) return;
      if (section) {
        section.button.setAttribute('aria-expanded', 'false');
        section.list.hidden = true;
      }
      section = next;
      if (section) {
        section.button.setAttribute('aria-expanded', 'true');
        section.list.hidden = false;
        // Keep the trigger and first link in view when an earlier list folds up.
        section.list.firstElementChild.scrollIntoView({block: 'nearest', behavior: 'instant'});
        section.button.scrollIntoView({block: 'nearest', behavior: 'instant'});
      }
    }
    for (const item of links.children) {
      const source = item.matches('a') ? item : item.querySelector('a');
      const link = node('a', 'block px-4 py-3 rounded-lg text-gray-800 font-medium hover:bg-[#1B5E20]/5 hover:text-[#1B5E20] transition-colors', source.textContent);
      link.href = source.getAttribute('href');
      const wrap = node('div', '');
      const menu = item.querySelector('[role=menu]');
      if (menu) {
        const top = node('div', 'mobile-category');
        const trigger = item.querySelector('button');
        const button = node('button', 'mobile-toggle');
        const list = node('ul', 'mobile-links');
        const group = {button, list};
        list.id = 'mobile-' + menu.id;
        list.hidden = true;
        list.setAttribute('aria-label', source.textContent);
        button.type = 'button';
        button.setAttribute('aria-label', trigger.getAttribute('aria-label'));
        button.setAttribute('aria-expanded', 'false');
        button.setAttribute('aria-controls', list.id);
        button.append(trigger.querySelector('svg').cloneNode(true));
        for (const child of menu.querySelectorAll('a')) {
          const li = document.createElement('li');
          const destination = node('a', '', child.textContent);
          destination.href = child.getAttribute('href');
          li.append(destination);
          list.append(li);
        }
        button.addEventListener('click', () => showSection(section === group ? null : group));
        button.addEventListener('keydown', event => {
          if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
          event.preventDefault();
          showSection(group);
          const entry = event.key === 'ArrowDown' ? list.firstElementChild : list.lastElementChild;
          entry.querySelector('a').focus();
        });
        top.append(link, button);
        wrap.append(top, list);
      } else wrap.append(link);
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
    const openLabel = i18n('Open menu', 'Ouvrir le menu');
    const closeLabel = i18n('Close menu', 'Fermer le menu');
    toggle.setAttribute('aria-label', openLabel);
    const burger = toggle.innerHTML;
    const cross = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="lucide lucide-x w-6 h-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
    let savedOverflow;
    function mobileOpen(open) {
      if (open) savedOverflow = document.body.style.overflow;
      else showSection(null);
      document.body.style.overflow = open ? 'hidden' : savedOverflow;
      toggle.setAttribute('aria-expanded', String(open));
      toggle.setAttribute('aria-label', open ? closeLabel : openLabel);
      toggle.innerHTML = open ? cross : burger;
      if (open) mobile.append(inner);
      expand(mobile, open);
      if (open) mobile.scrollTop = 0;
      else inner.remove();
      if (open && !reduced.matches) {
        [...inner.children].slice(0, -1).forEach((child, i) => child.animate(
          [{opacity: 0, transform: 'translateX(-20px)'}, {opacity: 1, transform: 'none'}],
          {duration: 300, delay: i * 50, easing: 'ease-out', fill: 'backwards'}
        ));
      }
    }
    toggle.addEventListener('click', event => {
      mobileOpen(mobile.hidden);
      if (!mobile.hidden && !event.detail) inner.querySelector('a').focus();
    });
    document.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      if (current) {
        const button = current.querySelector('button');
        const restore = current.contains(document.activeElement);
        showGroup(null);
        if (restore) button.focus();
      } else if (section) {
        const {button} = section;
        showSection(null);
        button.focus();
      } else if (!mobile.hidden) {
        mobileOpen(false);
        toggle.focus();
      }
    });
    mobile.addEventListener('click', event => {
      if (event.target.closest('a')) mobileOpen(false);
    });
    function dismissOutside(event) {
      if (current && !current.contains(event.target)) showGroup(null);
      if (!mobile.hidden && !mobile.contains(event.target) && !toggle.contains(event.target)) mobileOpen(false);
    }
    document.addEventListener('pointerdown', dismissOutside);
    document.addEventListener('focusin', dismissOutside);
    window.addEventListener('resize', () => {
      if (!mobile.hidden && !toggle.offsetWidth) {
        const restore = mobile.contains(document.activeElement);
        mobileOpen(false);
        if (restore) links.querySelector('a').focus();
      }
      if (current && toggle.offsetWidth) {
        const restore = current.contains(document.activeElement);
        showGroup(null);
        if (restore) toggle.focus();
      }
    });
    window.addEventListener('pagehide', () => {
      showGroup(null);
      if (!mobile.hidden) mobileOpen(false);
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
    function update() {
      const y = Math.max(0, scrollY);
      if ((y > 20) !== scrolled) {
        scrolled = !scrolled;
        header.classList.toggle('scrolled', scrolled);
      }
      if (y > 600 && !dock.isConnected) document.body.append(dock);
      if (y <= 600 && dock.isConnected) dock.remove();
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

  // Use the same Formspree action for AJAX and native browser submissions.
  // Never infer the recipient from fields supplied by a visitor.
  function normalPhone(value) {
    if (!/^\+?[\d\s().-]+$/.test(value)) return null;
    const digits = value.replace(/\D/g, '');
    if (value.startsWith('+')) return digits.length >= 8 && digits.length <= 15 ? '+' + digits : null;
    if (digits.length === 10) return '+1' + digits;
    if (digits.length === 11 && digits.startsWith('1')) return '+' + digits;
    return null;
  }

  function setupQuote(form) {
    const live = ['https://porta-potty.ca', 'https://www.porta-potty.ca'].includes(location.origin);
    if (live && (!window.fetch || !window.FormData || !window.AbortController)) return;
    const fields = ['name', 'phone', 'email', 'city', 'quantity', 'message'];
    const button = form.querySelector('[type=submit]');
    const label = button.lastChild;
    const originalLabel = label.textContent;
    const alert = document.getElementById('quote-error');
    const status = document.getElementById('quote-status');
    const input = key => form.elements.namedItem(key);
    const value = key => input(key).value.trim();
    let busy = false;

    const sending = i18n('Sending…', 'Envoi en cours…');
    const unavailable = i18n(
      'We couldn’t send your request. Please try again or use the phone number or email on this page.',
      'Impossible d’envoyer votre demande. Réessayez ou utilisez le téléphone ou le courriel indiqué sur cette page.'
    );
    const uncertain = i18n(
      'We couldn’t confirm your request. Please call or email us to check before sending it again.',
      'Nous n’avons pas pu confirmer votre envoi. Veuillez nous appeler ou nous écrire avant de réessayer.'
    );

    function clearError(field) {
      document.getElementById(field.id + '-error')?.remove();
      field.removeAttribute('aria-invalid');
      field.removeAttribute('aria-describedby');
    }

    function clearNotices() {
      alert.hidden = true;
      alert.textContent = '';
      status.textContent = '';
      delete status.dataset.state;
    }

    function showErrors(errors, summary) {
      let first;
      for (const key of fields) {
        if (!errors[key]) continue;
        const field = input(key);
        const explanation = node('p', 'field-error', errors[key]);
        explanation.id = field.id + '-error';
        field.after(explanation);
        field.setAttribute('aria-invalid', 'true');
        field.setAttribute('aria-describedby', explanation.id);
        first ||= field;
      }
      if (summary) {
        alert.hidden = false;
        alert.textContent = summary;
      }
      (first || alert).focus();
    }

    function validate() {
      const errors = {};
      if (!value('name')) errors.name = i18n('Please enter your name.', 'Veuillez entrer votre nom.');
      if (!normalPhone(value('phone'))) errors.phone = i18n(
        'Please enter a valid phone number.', 'Veuillez entrer un numéro de téléphone valide.');
      if (!value('email')) {
        errors.email = i18n('Please enter your email.', 'Veuillez entrer votre courriel.');
      } else if (input('email').validity.typeMismatch || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value('email'))) {
        errors.email = i18n('Please enter a valid email address.', 'Veuillez entrer un courriel valide.');
      }
      if (!value('city')) errors.city = i18n(
        'Please enter the city or location.', 'Veuillez entrer la ville ou le lieu.');
      if (!input('quantity').validity.valid) errors.quantity = i18n(
        'Enter a whole number of at least 1, or leave this blank.',
        'Entrez un nombre entier d’au moins 1 ou laissez ce champ vide.');
      if (value('message').length < 10) errors.message = i18n(
        'Please tell us a little about your project (at least 10 characters).',
        'Décrivez brièvement votre projet (au moins 10 caractères).');
      return errors;
    }

    function setBusy(state) {
      busy = state;
      form.setAttribute('aria-busy', String(state));
      button.disabled = state;
      label.textContent = state ? sending : originalLabel;
      for (const key of fields) input(key).readOnly = state;
      if (state) {
        status.dataset.state = 'sending';
        status.textContent = sending;
      } else {
        clearNotices();
      }
    }

    function serverErrors(code, issues) {
      const errors = {};
      for (const issue of issues) {
        if (!fields.includes(issue?.field)) continue;
        // Keep vendor responses out of the page and use the visitor’s language.
        errors[issue.field] = i18n('Please check this field.', 'Veuillez vérifier ce champ.');
      }
      if (Object.keys(errors).length) {
        showErrors(errors, i18n('Please check the highlighted fields.', 'Vérifiez les champs indiqués.'));
      } else if (code === 429) {
        showErrors({}, i18n('Too many requests. Please wait and try again.',
          'Trop de demandes. Veuillez patienter et réessayer.'));
      } else {
        showErrors({}, unavailable);
      }
    }

    form.addEventListener('input', ({target}) => {
      if (busy) return;
      clearNotices();
      if (target.hasAttribute('aria-invalid')) clearError(target);
    });

    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (busy || form.hidden) return;
      clearNotices();
      fields.forEach(key => clearError(input(key)));
      const errors = validate();
      if (Object.keys(errors).length) return showErrors(errors);
      if (input('_gotcha').value) return showErrors({}, unavailable);
      if (!live) {
        status.dataset.state = 'preview';
        status.textContent = i18n(
          'Preview only. Your details passed validation. No request was sent.',
          'Aperçu seulement. Vos renseignements sont valides. Aucune demande n’a été envoyée.'
        );
        status.focus();
        return;
      }

      const data = new FormData(form);
      for (const key of fields) data.set(key, value(key));
      data.set('phone', normalPhone(value('phone')));
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), 20000);
      let response;
      let result;
      setBusy(true);
      try {
        response = await fetch(form.action, {
          method: 'POST', body: data, headers: {Accept: 'application/json'},
          credentials: 'omit', redirect: 'error', referrerPolicy: 'origin', signal: controller.signal
        });
        if (response.status !== 204) result = await response.json();
      } catch {
        // A lost response can mean an accepted request. Never retry automatically.
      } finally {
        window.clearTimeout(timeout);
        setBusy(false);
      }

      if (!response) return showErrors({}, uncertain);
      const issues = Array.isArray(result?.errors) ? result.errors : [];
      if (!response.ok || issues.length || result?.error || result?.ok === false) {
        return serverErrors(response.status, issues);
      }
      if (response.status !== 204 && (!result || typeof result !== 'object' || Array.isArray(result))) {
        return showErrors({}, uncertain);
      }
      form.reset();
      form.hidden = true;
      status.dataset.state = 'success';
      status.append(
        node('strong', '', i18n('Thank you!', 'Merci!')),
        i18n('Your quote request has been sent.', 'Votre demande de soumission a été envoyée.')
      );
      status.focus();
    });
    // Retain native constraint validation when JavaScript is unavailable.
    form.noValidate = true;
  }

  document.querySelectorAll('form').forEach(form => {
    if (form.id === 'quote-form') setupQuote(form);
    else if (form.querySelector('select[id$="-duration"]')) {
      form.addEventListener('submit', event => event.preventDefault());
      calculator(form);
    }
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
  document.querySelectorAll('span.tabular-nums[data-total]').forEach(e => {
    e.dataset.count = e.dataset.total;
    e.dataset.suffix = e.textContent.slice(e.dataset.total.length);
    seen.observe(e);
  });
})();

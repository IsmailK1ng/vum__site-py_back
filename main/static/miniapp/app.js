/*
 * Мини-апп FAW для Telegram.
 *
 * Экран = функция, которая возвращает HTML; маршрут хранится в #/хеше.
 * Весь текст в шаблонах html`…` экранируется сам, готовая разметка — raw().
 * Действия: data-act="имя" на элементе → ACTIONS[имя](элемент).
 */
(function () {
  'use strict';

  const tg = window.Telegram && window.Telegram.WebApp;
  const initData = (tg && tg.initData) || '';
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const view = $('#view'), tabs = $('#tabs'), sheet = $('#sheet'), toastBox = $('#toast');

  let S = null;            // стартовый пакет с сервера
  let T = null;            // тексты выбранного языка
  let lang = null;
  let renderId = 0;        // чтобы опоздавший ответ не перерисовал другой экран
  const details = new Map();

  // ── Шаблоны ──────────────────────────────────────────────────────────────

  class Raw { constructor(s) { this.s = s; } }
  const raw = s => new Raw(s || '');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const out = v => v == null || v === false ? '' : v instanceof Raw ? v.s : Array.isArray(v) ? v.map(out).join('') : esc(v);
  const html = (s, ...v) => raw(s.reduce((acc, part, i) => acc + part + (i < v.length ? out(v[i]) : ''), ''));

  const PATHS = {
    home: '<path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/>',
    truck: '<path d="M2 6h11v11H2zM13 10h4.5L22 13.5V17h-9z"/><circle cx="6.5" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>',
    percent: '<path d="M19 5L5 19"/><circle cx="7.5" cy="7.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/>',
    pin: '<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.800 12 21 12 21z"/><circle cx="12" cy="9.500" r="2.500"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c.8-4.200 4-6 8-6s7.200 1.800 8 6"/>',
    wheel: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.500"/><path d="M3.500 10.500c4-1.500 13-1.500 17 0M10.500 14.300L8.500 20M13.500 14.300l2 5.700"/>',
    phone: '<path d="M5 3h4l2 5-2.500 1.500a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/>',
    heart: '<path d="M12 20.500S3.500 15.500 3.500 9.200A4.700 4.700 0 0 1 12 6.500a4.700 4.700 0 0 1 8.500 2.700c0 6.300-8.500 11.300-8.500 11.300z"/>',
    share: '<path d="M12 15V3M7.500 7L12 3l4.500 4M5 12v8h14v-8"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M16.500 16.500L21 21"/>',
    down: '<path d="M6 9l6 6 6-6"/>',
    right: '<path d="M9 5l7 7-7 7"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    news: '<path d="M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M8 9h5M8 13h5"/>',
    gift: '<path d="M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7S10.500 3 8 3.500 8 7 12 7zM12 7s1.500-4 4-3.500S16 7 12 7z"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.7.400-1 .8-1 1.700M12 16.800v.1"/>',
    hands: '<path d="M3 8h4l5-2 5 2h4v8h-3l-5 4-6-4H3zM12 6L9 10.500c1.500 1 3 .5 4-.5l5 5"/>',
    file: '<path d="M6 3h8l4 4v14H6zM14 3v4h4M12 11v6M9.500 14.500L12 17l2.500-2.500"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.500 2"/>',
    mail: '<path d="M3 6h18v12H3zM3 7l9 6 9-6"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    edit: '<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3"/>',
    link: '<path d="M9 5H5v14h14v-4M13 4h7v7M20 4l-9 9"/>',
  };
  const icon = name => raw(`<svg viewBox="0 0 24 24" aria-hidden="true">${PATHS[name]}</svg>`);

  // ── Форматирование ───────────────────────────────────────────────────────

  const NB = ' ';
  const group = n => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, NB);
  const money = n => group(n) + NB + T.currency;
  const priceText = p => !p.price ? T.no_price : p.price_from ? T.from_price(money(p.price)) : money(p.price);
  const priceHtml = p => html`${priceText(p)}${p.price_old && html`<s>${group(p.price_old)}</s>`}`;
  const parseDay = iso => { const [y, m, d] = iso.split('-').map(Number); return { y, m, d, w: new Date(y, m - 1, d).getDay() }; };
  const dayText = (iso, year) => {
    const { y, m, d } = parseDay(iso), name = T.months[m - 1];
    const text = lang === 'uz' ? `${d}-${name}` : `${d} ${name}`;
    return year ? `${text} ${y}` : text;
  };
  const telHref = raw_ => {
    let d = String(raw_).replace(/\D/g, '');
    if (d.length === 9) d = '998' + d;
    return 'tel:+' + d;
  };
  const prettyPhone = p => p.replace(/^\+998(\d\d)(\d{3})(\d\d)(\d\d)$/, `+998${NB}$1${NB}$2${NB}$3${NB}$4`);
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

  // «Автосамосвал FAW Tiger V (4 м³), VUM1110» → «Автосамосвал (4 м³)» + «Tiger V · VUM1110»
  function names(p) {
    const code = (p.title.match(/VUM\s?\d+/) || [''])[0];
    const short = cap(p.title.replace(code, '').replace(/FAW\s+Tiger\s+V[HR]?(?![A-Za-z])/i, '')
      .replace(/\s+,/g, ',').replace(/,(\s*,)+/g, ',').replace(/\s+/g, ' ').replace(/^[\s,]+|[\s,]+$/g, ''));
    return { short: short || p.title, tag: [S.platforms[p.platform], code].filter(Boolean).join(' · ') };
  }

  const byId = id => S.products.find(p => p.id === Number(id));
  const shown = key => !S.hidden.includes(key);

  function calc(price, down, term) {            // та же формула — leasing_calc.py
    const L = S.leasing;
    const limit = Object.keys(L.rates).map(Number).sort((a, b) => a - b).find(m => term <= m) || 60;
    const rate = L.rates[limit], downSum = Math.round(price * down / 100), base = price - downSum;
    const fin = base + Math.round(base * L.extra), mr = rate / 12, pow = Math.pow(1 + mr, term);
    const monthly = Math.round(fin * mr * pow / (pow - 1));
    return { price, down, downSum, fin, rate, term, monthly, total: monthly * term, mr };
  }

  // ── Сервер ───────────────────────────────────────────────────────────────

  async function api(path, body) {
    const isForm = body instanceof FormData;
    let res, data;
    try {
      const [p, q] = path.split('?');
      res = await fetch(`/api/miniapp/${p}?${new URLSearchParams({ ...(lang && { lang }), ...Object.fromEntries(new URLSearchParams(q)) })}`, {
        method: body ? 'POST' : 'GET',
        headers: {
          ...(initData && { 'X-Telegram-Init-Data': initData }),
          ...(body && !isForm && { 'Content-Type': 'application/json' }),
        },
        body: body && (isForm ? body : JSON.stringify(body)),
      });
    } catch (e) { throw { error: 'network' }; }
    try { data = await res.json(); } catch (e) { throw { error: res.status === 413 ? 'file_size' : 'server', field: res.status === 413 ? 'file' : '' }; }
    if (!data.ok) throw data;
    return data;
  }
  const applyMe = d => Object.assign(S, { user: d.user, wishlist: d.wishlist, recent: d.recent, test_drive: d.test_drive });
  const errText = e => T.err[e.error] || T.err.server;

  // ── Telegram ─────────────────────────────────────────────────────────────

  const since = v => !!(tg && tg.isVersionAtLeast && tg.isVersionAtLeast(v));
  const haptic = (kind = 'light') => {
    if (!since('6.1')) return;
    kind === 'success' || kind === 'error' ? tg.HapticFeedback.notificationOccurred(kind) : tg.HapticFeedback.impactOccurred(kind);
  };
  function openUrl(url) {
    const abs = new URL(url, location.origin).href;
    if (initData && /^https:\/\/t\.me\//.test(abs)) tg.openTelegramLink(abs);
    else if (initData && /^https?:/.test(abs)) tg.openLink(abs);
    else window.open(abs, '_blank', 'noopener');
  }
  const ask = text => new Promise(ok => since('6.2') && initData ? tg.showConfirm(text, ok) : ok(window.confirm(text)));
  let toastTimer;
  function toast(text) {
    toastBox.textContent = text; toastBox.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { toastBox.hidden = true; }, 3200);
  }
  function applyTheme() {
    const dark = initData ? tg.colorScheme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    const css = getComputedStyle(document.documentElement);
    if (since('6.1')) { tg.setHeaderColor(css.getPropertyValue('--bg').trim()); tg.setBackgroundColor(css.getPropertyValue('--bg').trim()); }
    if (since('7.10')) tg.setBottomBarColor(css.getPropertyValue('--surface').trim());
  }

  // ── Маршруты ─────────────────────────────────────────────────────────────

  const TABS = [
    ['', 'home', 'tab_home'], ['catalog', 'truck', 'tab_catalog'], ['leasing', 'percent', 'tab_leasing'],
    ['dealers', 'pin', 'tab_dealers'], ['profile', 'user', 'tab_profile'],
  ];
  const isTab = name => TABS.some(([key]) => key === name);
  const scrolls = new Map();
  let depth = 0, current = null;

  function parseHash() {
    const h = location.hash.startsWith('#/') ? location.hash.slice(2) : '';
    const [path, query] = h.split('?');
    const [name, arg] = path.split('/');
    return { full: h, name, arg, q: new URLSearchParams(query) };
  }
  function go(path, replace) {
    if (current) scrolls.set(current, window.scrollY);
    scrolls.delete(path);
    if (replace) history.replaceState(null, '', '#/' + path);
    else { history.pushState(null, '', '#/' + path); depth++; }
    render();
  }
  function goTab(path) { depth = 0; go(path, true); }
  function back() {
    if (!sheet.hidden) return closeSheet();
    if (depth > 0) history.back(); else goTab('');
  }
  window.addEventListener('popstate', () => { if (current) scrolls.set(current, window.scrollY); depth = Math.max(0, depth - 1); closeSheet(); render(); });

  function render() {
    const r = parseHash(), id = ++renderId;
    const screen = SCREENS[r.name] || SCREENS[''];
    const tabbed = isTab(r.name);
    current = r.full;
    document.body.className = tabbed ? '' : r.name === 'product' ? 'has-buybar' : 'no-tabs';
    tabs.hidden = !tabbed;
    if (tabbed) {
      tabs.innerHTML = html`${TABS.filter(([k]) => !k || k === 'profile' || shown(k)).map(([key, ic, label]) =>
        html`<a href="#/${key}" data-tab ${key === r.name && raw('aria-current="page"')}>${icon(ic)}${T[label]}</a>`)}`.s;
    }
    if (since('6.1')) tabbed ? tg.BackButton.hide() : tg.BackButton.show();
    view.innerHTML = out(screen(r, { live: () => id === renderId }));
    if (AFTER[r.name]) AFTER[r.name](r, () => id === renderId);
    window.scrollTo(0, scrolls.get(r.full) || 0);
  }

  // ── Общие куски ──────────────────────────────────────────────────────────

  const loader = html`<div class="loader small" role="status"><i></i><i></i><i></i></div>`;
  const stage = (src, eager) => html`<div class="stage">${src && html`<img src="${src}" alt="" ${eager ? '' : raw('loading="lazy"')} decoding="async">`}</div>`;
  const heart = p => html`<button class="heart" data-act="fav" data-id="${p.id}" aria-pressed="${S.wishlist.includes(p.id)}" aria-label="${S.wishlist.includes(p.id) ? T.fav_remove : T.fav_add}">${icon('heart')}</button>`;
  const card = p => {
    const n = names(p);
    return html`<article class="card">${stage(p.image)}
      <a class="card-text" href="#/product/${p.id}"><span class="card-tag">${n.tag}</span><h3>${n.short}</h3>
      <span class="card-specs">${p.specs.map(cap).join(' · ')}</span><span class="price num">${priceHtml(p)}</span></a>${heart(p)}</article>`;
  };
  const empty = (title, text, buttons) => html`<div class="empty"><div class="slats"><i></i><i></i><i></i></div><h1>${title}</h1><p>${text}</p>${buttons}</div>`;
  const title = (text, sub) => html`<div class="page-title"><h1>${text}</h1>${sub && html`<p>${sub}</p>`}</div>`;
  const section = (head, link, body) => html`<section class="section"><div class="section-head"><h2>${head}</h2>${link && html`<a href="#/${link}">${T.all}</a>`}</div>${body}</section>`;
  const newsCard = n => html`<a class="news-card" href="#/article/${n.id}">${n.image ? html`<img src="${n.image}" alt="" loading="lazy">` : html`<div class="blank"></div>`}<div><time>${dayText(n.date, true)}</time><h3>${n.title}</h3></div></a>`;
  const rows = list => html`<dl class="rows">${list.map(([k, v]) => html`<div><dt>${k}</dt><dd class="num">${v}</dd></div>`)}</dl>`;
  const langSwitch = () => html`<div class="langs" role="group" aria-label="${T.language}">${['ru', 'uz', 'en'].map(l => html`<button data-act="lang" data-lang="${l}" aria-pressed="${l === lang}">${l.toUpperCase()}</button>`)}</div>`;

  const pickProduct = id => {
    const p = id && byId(id);
    return html`<div data-field="product_id"><span class="label">${T.model}</span><button type="button" class="pick" data-act="pick-product">
      ${p ? stage(p.image, true) : html`<span class="pin">${icon('truck')}</span>`}
      <span>${p ? html`<b>${names(p).short}</b><small>${names(p).tag}</small>` : html`<b>${T.choose_model}</b>`}</span><em>${p ? T.change : icon('right')}</em></button></div>`;
  };

  // Имя, телефон и регион спрашиваем один раз; дальше — строка «Имя, номер · Изменить»
  function contactBlock(forceOpen) {
    const u = S.user;
    if (!u) return guestNote();
    if (u.registered && u.region && !forceOpen) {
      return html`<div id="contact"><span class="label">${T.your_data}</span><button type="button" class="pick" data-act="contact-edit"><span class="pin">${icon('user')}</span><span><b>${u.name}</b><small class="num">${prettyPhone(u.phone)}</small></span><em>${T.change}</em></button></div>`;
    }
    return html`<div id="contact" data-open class="stack">
      <label class="field" data-field="name"><span>${T.name}</span><input class="input" name="name" autocomplete="name" maxlength="100" value="${u.name || u.tg_name}"></label>
      <div data-field="phone"><label class="field"><span>${T.phone}</span><input class="input num" name="phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="+998 90 123 45 67" value="${u.phone}"></label>
      ${since('6.9') && html`<button type="button" class="btn alt" style="margin-top:8px" data-act="share-phone">${icon('phone')}${T.share_phone}</button>`}</div>
      <label class="field" data-field="region"><span>${T.region}</span><select class="input" name="region"><option value="">${T.region_none}</option>${S.regions.map(r => html`<option value="${r.key}" ${r.key === u.region && raw('selected')}>${r.label}</option>`)}</select></label></div>`;
  }
  const guestNote = () => html`<div class="panel"><p>${T.guest_note}</p>${S.bot_username && html`<button type="button" class="btn" style="margin-top:12px" data-act="open" data-url="https://t.me/${S.bot_username}">${T.open_bot}</button>`}</div>`;
  const submitBtn = text => S.user && html`<button class="btn" type="submit">${text}</button>`;
  function readContact(form) {
    if (!$('#contact[data-open]', form)) return {};
    return { name: form.elements.name.value, phone: form.elements.phone.value, region: form.elements.region.value };
  }

  function showError(form, e) {
    $$('.invalid', form).forEach(el => { el.classList.remove('invalid'); const m = $('.error', el); if (m) m.remove(); });
    if (!e) return;
    haptic('error');
    if (['name', 'phone', 'region'].includes(e.field) && !$('#contact[data-open]', form) && $('#contact', form)) $('#contact', form).outerHTML = contactBlock(true).s;
    const box = e.field && $(`[data-field="${e.field}"]`, form);
    if (!box) return toast(errText(e));
    box.classList.add('invalid');
    const message = html`<p class="error" role="alert">${errText(e)}</p>`.s;
    const share = $('[data-act="share-phone"]', box);      // ошибка — сразу под полем, а не под кнопкой
    if (share) share.insertAdjacentHTML('beforebegin', message); else box.insertAdjacentHTML('beforeend', message);
    box.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
  async function submit(form, path, body, done) {
    const btn = $('[type=submit]', form);
    if (btn.disabled) return;
    showError(form, null);
    btn.disabled = true;
    try {
      const data = await api(path, body);
      if (data.user) applyMe(data);
      haptic('success');
      done();
    } catch (e) {
      if (!e.error) throw e;
      showError(form, e);
    } finally { btn.disabled = false; }
  }

  // ── Экраны ───────────────────────────────────────────────────────────────

  const filter = { cat: '', platform: '', q: '', sort: '' };
  const lease = { id: null, down: 30, term: 60 };
  const drive = { product: null, dealer: null, date: null, time: null };
  const leadForm = { interest: 'buy', product: null };
  let heroPlatform = null, dealerCity = '', offerType = '', partnerFile = null;

  const priced = () => S.products.filter(p => p.price);
  const platformKeys = () => Object.keys(S.platforms).filter(k => S.products.some(p => p.platform === k));

  function heroHtml() {
    const keys = platformKeys();
    if (!keys.length) return '';
    if (!keys.includes(heroPlatform)) heroPlatform = keys[0];
    const list = S.products.filter(p => p.platform === heroPlatform);
    const p = list.find(x => x.category !== 'shassi' && x.image) || list[0];
    const prices = list.map(x => x.price).filter(Boolean);
    return html`<section class="hero" id="hero"><div class="hero-tabs" role="tablist">${keys.map(k => html`<button role="tab" data-act="hero" data-key="${k}" aria-selected="${k === heroPlatform}">${S.platforms[k]}</button>`)}</div>
      <a class="hero-truck" href="#/product/${p.id}" aria-label="${p.title}">${p.image && html`<img src="${p.image}" alt="">`}</a>
      <div class="hero-foot"><div><div class="hero-name">${S.platforms[heroPlatform]}</div>${prices.length > 0 && html`<div class="hero-price num">${T.from_price(money(Math.min(...prices)))}</div>`}</div>
      <a class="hero-cta" href="#/catalog?platform=${heroPlatform}">${T.models(list.length)}</a></div></section>`;
  }

  const tdCard = td => html`<div class="panel"><span class="tag">${td.status === 'confirmed' ? T.td_confirmed : T.td_new}</span><h2>${T.td_active}</h2>
    <div style="margin-top:12px">${rows([[T.model, td.title || '—'], [T.date, dayText(td.date) + (td.time ? `, ${td.time}` : '')], ...(td.dealer ? [[T.dealer, td.dealer]] : [])])}</div>
    <button class="btn danger" data-act="td-cancel" data-id="${td.id}">${T.td_cancel}</button></div>`;

  const SCREENS = {
    ''() {
      const acts = [
        ['test_drive', 'testdrive', 'wheel', T.td, T.td_sub], ['leasing', 'leasing', 'percent', T.leasing, T.leasing_sub],
        ['lead', 'lead', 'phone', T.lead, T.lead_sub], ['dealers', 'dealers', 'pin', T.tab_dealers, T.dealers_all],
      ].filter(a => shown(a[0]));
      const bodies = Object.keys(S.categories).map(k => [k, S.products.filter(p => p.category === k)]).filter(([, l]) => l.length);
      const recent = S.recent.map(byId).filter(Boolean);
      const more = [
        ['promotions', 'promos', 'gift', T.promos], ['news', 'news', 'news', T.news], ['faq', 'faq', 'help', T.faq],
        ['contacts', 'contacts', 'phone', T.contacts], ['partner', 'partner', 'hands', T.partner],
      ].filter(a => shown(a[0]));
      return html`<div class="top"><img src="${document.body.dataset.logo}" alt="VUM" width="70" height="24">${langSwitch()}</div>
        ${heroHtml()}
        <div class="actions">${acts.map(([, path, ic, b, s]) => html`<a class="action" href="#/${path}" ${isTab(path) && raw('data-tab')}>${icon(ic)}<b>${b}</b><span>${s}</span></a>`)}</div>
        ${S.test_drive && html`<div class="section">${tdCard(S.test_drive)}</div>`}
        ${shown('promotions') && S.promotions.length > 0 && section(T.promos, 'promos', html`<div class="scroller">${S.promotions.map(p => html`<a class="news-card" href="#/promos">${p.image ? html`<img src="${p.image}" alt="">` : ''}<div>${p.days_left != null && html`<time>${T.days_left(p.days_left)}</time>`}<h3>${p.title}</h3></div></a>`)}</div>`)}
        ${section(T.body_types, 'catalog', html`<div class="bodies">${bodies.map(([k, l]) => html`<a class="body" href="#/catalog?cat=${k}"><b>${S.categories[k]}</b><span>${T.models(l.length)}</span>${(l.find(p => p.image) || {}).image && html`<img src="${l.find(p => p.image).image}" alt="" loading="lazy">`}</a>`)}</div>`)}
        ${recent.length > 0 && section(T.recent, '', html`<div class="scroller">${recent.map(p => html`<a class="mini" href="#/product/${p.id}">${stage(p.image)}<div><span class="card-tag">${names(p).tag}</span><h3>${names(p).short}</h3></div></a>`)}</div>`)}
        ${shown('news') && S.news.length > 0 && section(T.news, 'news', html`<div class="scroller">${S.news.map(newsCard)}</div>`)}
        ${section(T.more, '', html`<div class="links">${more.map(([, path, ic, b]) => html`<a href="#/${path}">${icon(ic)}${b}${icon('right')}</a>`)}${S.catalog_pdf && html`<button data-act="open" data-url="${S.catalog_pdf}">${icon('file')}${T.pdf}${icon('right')}</button>`}</div>`)}`;
    },

    catalog(r) {
      if (r.q.has('cat') || r.q.has('platform')) {
        Object.assign(filter, { cat: r.q.get('cat') || '', platform: r.q.get('platform') || '', q: '' });
        history.replaceState(null, '', '#/catalog'); current = 'catalog';
      }
      return html`<h1 class="page-title">${T.tab_catalog}</h1>
        <label class="search">${icon('search')}<input class="input" type="search" id="q" value="${filter.q}" placeholder="${T.search}" aria-label="${T.search}" enterkeyhint="search"></label>
        <div class="filters" id="filters"></div><div id="list"></div>`;
    },

    product(r) {
      const p = byId(r.arg);
      if (!p) return empty(T.err.not_found, '', html`<a class="btn" href="#/catalog" data-tab>${T.to_catalog}</a>`);
      const n = names(p), best = p.price && shown('leasing') && calc(p.price, 30, 60);
      return html`<div class="gallery"><div class="gallery-track" id="track">${stage(p.image, true)}</div><div class="dots" id="dots"></div>
          <button class="share" data-act="share" data-id="${p.id}" aria-label="${T.share}">${icon('share')}</button>${heart(p)}</div>
        <div style="margin-top:18px"><span class="card-tag">${[n.tag, p.year].filter(Boolean).join(' · ')}</span><h1>${n.short}</h1><div class="product-price num">${priceHtml(p)}</div></div>
        ${best && html`<a class="offer" href="#/leasing?id=${p.id}"><span>${T.leasing_from(money(best.monthly), 30, 60)}</span><b>${T.calc}</b></a>`}
        <div class="specs">${p.specs.map(s => html`<div>${cap(s)}</div>`)}</div><div id="more">${loader}</div>
        <div class="buybar"><div>${shown('test_drive') && html`<a class="btn alt" href="#/testdrive?id=${p.id}">${T.td}</a>`}${shown('lead') && html`<a class="btn" href="#/lead?id=${p.id}">${T.lead}</a>`}</div></div>`;
    },

    leasing(r) {
      if (r.q.has('id')) lease.id = Number(r.q.get('id'));
      const list = priced();
      if (!list.some(p => p.id === lease.id)) lease.id = (list[0] || {}).id;
      if (!lease.id) return empty(T.nothing, '', '');
      return html`${title(T.leasing)}<div class="stack" style="gap:20px" id="lease">
        <div id="lease-model">${pickProduct(lease.id)}</div>
        <div><span class="label">${T.down}</span><div class="seg">${S.leasing.downs.map(d => html`<button data-act="lease" data-key="down" data-val="${d}" aria-pressed="${d === lease.down}">${d}%</button>`)}</div></div>
        <div><span class="label">${T.term}</span><div class="seg">${S.leasing.terms.map(t => html`<button data-act="lease" data-key="term" data-val="${t}" aria-pressed="${t === lease.term}">${t}</button>`)}</div></div>
        <div id="lease-result"></div><a class="btn" href="#/leasing-apply">${T.leasing_apply}</a><p class="muted">${T.calc_note}</p></div>`;
    },

    'leasing-apply'() {
      const p = byId(lease.id);
      if (!p || !p.price) return SCREENS.leasing(parseHash());
      const c = calc(p.price, lease.down, lease.term);
      return html`${title(T.leasing_request)}<form class="stack" data-form="leasing"><div class="panel">${rows([[T.model, names(p).short], [T.down, `${c.down}% · ${money(c.downSum)}`], [T.term, c.term], [T.monthly, money(c.monthly)]])}</div>${contactBlock()}${submitBtn(T.leasing_apply)}</form>`;
    },

    dealers() {
      const cities = [...new Set(S.dealers.map(d => d.city))];
      const list = S.dealers.filter(d => !dealerCity || d.city === dealerCity);
      return html`<h1 class="page-title">${T.tab_dealers}</h1>
        <div class="scroller" style="margin-bottom:12px">${['', ...cities].map(c => html`<button class="chip" data-act="city" data-city="${c}" aria-pressed="${c === dealerCity}">${c || T.dealers_all}</button>`)}</div>
        <div class="stack">${list.map(d => html`<article class="panel"><span class="card-tag">${d.city}</span><h2>${d.name}</h2>
          <p class="muted" style="margin-top:6px;white-space:pre-line">${[d.address, d.hours].filter(Boolean).join('\n')}</p>
          <div class="dealer-foot">${d.phone && html`<a class="btn alt" href="${telHref(d.phone)}">${icon('phone')}${T.call}</a>`}${d.map_url && html`<button class="btn alt" data-act="open" data-url="${d.map_url}">${icon('pin')}${T.map}</button>`}</div>
          ${shown('test_drive') && html`<a class="btn" style="margin-top:8px;min-height:44px;font-size:14px" href="#/testdrive?dealer=${d.id}">${T.td_submit}</a>`}</article>`)}</div>`;
    },

    testdrive(r) {
      if (S.test_drive) return html`${title(T.td)}<div class="stack">${tdCard(S.test_drive)}<p class="muted">${T.td_one}</p></div>`;
      if (r.q.has('id')) drive.product = Number(r.q.get('id'));
      if (r.q.has('dealer')) drive.dealer = Number(r.q.get('dealer'));
      const d = S.dealers.find(x => x.id === drive.dealer);
      const [today] = S.td.dates;
      const busy = t => drive.date === today && t <= S.td.now;
      if (drive.time && busy(drive.time)) drive.time = null;
      return html`${title(T.td)}<form class="stack" data-form="testdrive">${pickProduct(drive.product)}
        <div data-field="dealer_id"><span class="label">${T.dealer}</span><button type="button" class="pick" data-act="pick-dealer"><span class="pin">${icon('pin')}</span><span>${d ? html`<b>${d.name}</b><small>${d.city}</small>` : html`<b>${T.choose_dealer}</b>`}</span><em>${d ? T.change : icon('right')}</em></button></div>
        <div data-field="date"><span class="label">${T.date}</span><div class="scroller" id="days">${S.td.dates.map(iso => { const x = parseDay(iso); return html`<button type="button" class="day" data-act="td-set" data-key="date" data-val="${iso}" aria-pressed="${iso === drive.date}" aria-label="${dayText(iso)}">${iso === today ? T.today : T.days[x.w]}<b>${x.d}</b>${T.months[x.m - 1].slice(0, 3)}</button>`; })}</div></div>
        <div data-field="time"><span class="label">${T.time}</span><div class="grid-btns">${S.td.slots.map(t => html`<button type="button" class="num" data-act="td-set" data-key="time" data-val="${t}" aria-pressed="${t === drive.time}" ${busy(t) && raw('disabled')}>${t}</button>`)}</div></div>
        ${contactBlock()}${submitBtn(T.td_submit)}</form>`;
    },

    lead(r) {
      leadForm.product = r.q.has('id') ? Number(r.q.get('id')) : null;
      return html`${title(T.lead, T.lead_sub)}<form class="stack" data-form="lead">${leadForm.product && pickProduct(leadForm.product)}
        <div data-field="interest"><span class="label">${T.interest}</span><div class="grid-btns two">${['buy', 'price', 'service', 'other'].map(k => html`<button type="button" data-act="interest" data-key="${k}" aria-pressed="${k === leadForm.interest}">${T['i_' + k]}</button>`)}</div></div>
        <label class="field"><span>${T.comment} <small>${T.optional}</small></span><textarea class="input" name="comment" maxlength="1000" rows="3"></textarea></label>
        ${contactBlock()}${submitBtn(T.lead_submit)}</form>`;
    },

    partner() {
      partnerFile = null;
      return html`${title(T.partner, T.p_intro)}<form class="stack" data-form="partner">
        <div data-field="offer_type"><span class="label">${T.p_type}</span><div class="grid-btns two">${S.partner_types.map(k => html`<button type="button" data-act="offer" data-key="${k}" aria-pressed="${k === offerType}">${T.p_types[k] || k}</button>`)}</div></div>
        <label class="field" data-field="full_name"><span>${T.p_name}</span><input class="input" name="full_name" maxlength="200" autocomplete="name" value="${S.user ? S.user.name : ''}"></label>
        <label class="field" data-field="company"><span>${T.p_company}</span><input class="input" name="company" maxlength="200" autocomplete="organization"></label>
        <label class="field" data-field="contact"><span>${T.p_contact}</span><input class="input" name="contact" maxlength="100" value="${S.user ? S.user.phone : ''}"></label>
        <div data-field="file"><span class="label">${T.p_file} <small>${T.optional}</small></span><label class="pick" style="cursor:pointer"><span class="pin">${icon('file')}</span><span><b id="file-name">${T.p_file_choose}</b><small>${T.p_file_hint}</small></span><em>${icon('right')}</em><input type="file" name="file" accept=".pdf,.doc,.docx,.xls,.xlsx" style="position:absolute;opacity:0;width:1px;height:1px"></label></div>
        ${S.user ? submitBtn(T.p_submit) : guestNote()}</form>`;
    },

    profile() {
      const u = S.user, favs = S.wishlist.map(byId).filter(Boolean);
      return html`<div class="top"><h1>${u && u.registered ? u.name : T.tab_profile}</h1>${langSwitch()}</div>
        ${!u ? guestNote() : u.registered
          ? html`<div class="links"><div>${icon('phone')}<div class="num">${prettyPhone(u.phone)}</div></div>${u.region && html`<div>${icon('pin')}<div>${(S.regions.find(x => x.key === u.region) || {}).label || u.region}</div></div>`}<a href="#/edit">${icon('edit')}${T.edit}${icon('right')}</a></div>`
          : html`<div class="panel"><h2>${T.profile_guest}</h2><p class="muted" style="margin:6px 0 14px">${T.profile_guest_sub}</p><a class="btn" href="#/edit">${T.edit}</a></div>`}
        ${S.test_drive && html`<div class="section">${tdCard(S.test_drive)}</div>`}
        ${section(T.fav, '', favs.length ? html`<div class="stack">${favs.map(card)}</div>` : html`<div class="panel muted">${T.fav_empty}</div>`)}`;
    },

    edit: () => html`${title(T.your_data)}<form class="stack" data-form="profile">${contactBlock(true)}${submitBtn(T.save)}</form>`,

    news: () => html`${title(T.news)}<div class="stack" id="feed"></div><div id="feed-more">${loader}</div>`,
    article: () => html`<div id="article">${loader}</div>`,

    promos: () => S.promotions.length ? html`${title(T.promos)}<div class="stack">${S.promotions.map(p => html`<article class="panel promo">${p.image && html`<img src="${p.image}" alt="">`}${p.days_left != null && html`<span class="tag">${T.days_left(p.days_left)}</span>`}<h2>${p.title}</h2><p>${p.description}</p>${p.link && html`<button class="btn alt" data-act="open" data-url="${p.link}">${p.button || T.on_site}</button>`}</article>`)}</div>`
      : empty(T.promos_empty, T.promos_empty_sub, html`<a class="btn" href="#/catalog" data-tab>${T.to_catalog}</a>`),

    faq: () => html`${title(T.faq)}${S.faq.map(f => html`<details><summary>${f.q}${icon('down')}</summary><div class="details-body prose">${raw(f.a)}</div></details>`)}${shown('lead') && html`<a class="btn alt" style="margin-top:16px" href="#/lead">${T.lead}</a>`}`,

    contacts() {
      const c = S.contacts;
      return html`${title(T.contacts)}<div class="links">
        ${c.phones.map(p => html`<a href="${telHref(p)}">${icon('phone')}<div class="num">${p}<small>${T.phone}</small></div>${icon('right')}</a>`)}
        ${c.email && html`<a href="mailto:${c.email}">${icon('mail')}<div>${c.email}<small>${T.email}</small></div>${icon('right')}</a>`}
        ${c.address && (c.map_url ? html`<button data-act="open" data-url="${c.map_url}">${icon('pin')}<div>${c.address}<small>${T.address}</small></div>${icon('right')}</button>` : html`<div>${icon('pin')}<div>${c.address}<small>${T.address}</small></div></div>`)}
        ${c.hours && html`<div>${icon('clock')}<div>${c.hours}<small>${T.hours}</small></div></div>`}
        ${c.website && html`<button data-act="open" data-url="${c.website}">${icon('globe')}<div>${c.website.replace(/^https?:\/\//, '').replace(/\/$/, '')}<small>${T.website}</small></div>${icon('right')}</button>`}</div>
        ${c.socials.length > 0 && section(T.socials, '', html`<div class="links">${c.socials.map(s => html`<button data-act="open" data-url="${s.url}">${icon('link')}${s.label}${icon('right')}</button>`)}</div>`)}`;
    },

    done(r) {
      const key = ['leasing', 'td', 'partner'].includes(r.arg) ? r.arg : 'lead';
      return empty(T['done_' + key], T[`done_${key}_sub`] || T.done_lead_sub, html`<a class="btn" href="#/" data-tab>${T.to_home}</a><a class="btn alt" href="#/catalog" data-tab>${T.to_catalog}</a>`);
    },
  };

  // ── После отрисовки ──────────────────────────────────────────────────────

  const AFTER = {
    catalog() { drawCatalog(); },
    leasing() { drawLease(); },
    testdrive() { const on = $('#days [aria-pressed=true]'); if (on) $('#days').scrollLeft = on.offsetLeft - 120; },

    async product(r, live) {
      if (!byId(r.arg)) return;
      const key = `${lang}:${r.arg}`;
      try {
        if (!details.has(key)) details.set(key, (await api(`products/${r.arg}/`)).product);
      } catch (e) {
        if (live()) $('#more').innerHTML = html`<p class="muted" style="margin:20px 0 10px">${errText(e)}</p><button class="btn alt" data-act="rerender">${T.retry}</button>`.s;
        return;
      }
      const id = Number(r.arg);
      S.recent = [id, ...S.recent.filter(x => x !== id)].slice(0, 8);
      if (!live()) return;
      const p = details.get(key), known = p.specs.map(s => s.toLowerCase());
      const features = p.features.filter(f => !known.includes(f.toLowerCase()));   // уже показаны плитками выше
      const row = text => {
        const i = text.indexOf(':'), v = text.slice(i + 1).trim();
        if (i < 1 || i > 45 || !v) return html`<div class="wide"><dd>${text}</dd></div>`;
        return html`<div class="${v.length > 60 ? 'wide' : ''}"><dt>${text.slice(0, i)}</dt><dd>${v}</dd></div>`;
      };
      $('#more').innerHTML = html`${features.length > 0 && section(T.features, '', html`<div class="panel"><ul class="ticks">${features.map(f => html`<li>${cap(f)}</li>`)}</ul></div>`)}
        ${p.params.length > 0 && section(T.params, '', p.params.map((g, i) => html`<details ${i === 0 && raw('open')}><summary>${g.label}${icon('down')}</summary><div class="details-body"><dl class="rows">${g.items.map(row)}</dl></div></details>`))}
        <button class="btn alt" style="margin-top:20px" data-act="open" data-url="${S.site_url}/${lang === 'uz' ? '' : lang + '/'}products/${p.slug}/">${T.on_site}</button>`.s;
      if (p.images.length > 1) {
        const track = $('#track'), dots = $('#dots');
        track.insertAdjacentHTML('beforeend', html`${p.images.slice(1).map(src => stage(src))}`.s);
        dots.innerHTML = p.images.map((_, i) => `<i class="${i ? '' : 'on'}"></i>`).join('');
        track.addEventListener('scroll', () => {
          const n = Math.round(track.scrollLeft / track.clientWidth);
          [...dots.children].forEach((d, i) => d.classList.toggle('on', i === n));
        }, { passive: true });
      }
    },

    news(r, live) { feed.page = 0; loadFeed(live); },

    async article(r, live) {
      try {
        const { item: n } = await api(`news/${r.arg}/`);
        if (!live()) return;
        const block = b => html`${b.title && html`<h2>${b.title}</h2>`}${b.html && html`<div class="text">${raw(b.html)}</div>`}${b.url && (
          b.type === 'image' ? html`<img src="${b.url}" alt="" loading="lazy">`
            : b.type === 'video' ? html`<video src="${b.url}" controls playsinline preload="metadata"></video>`
              : html`<button class="btn alt" style="margin:14px 0" data-act="open" data-url="${b.url}">${T.watch}</button>`)}`;
        $('#article').innerHTML = html`<article class="article"><time>${dayText(n.date, true)}</time><h1>${n.title}</h1>${n.image && html`<img src="${n.image}" alt="">`}${n.blocks.length ? n.blocks.map(b => html`<div class="block">${block(b)}</div>`) : html`<p>${n.desc}</p>`}</article>`.s;
      } catch (e) {
        if (live()) $('#article').innerHTML = empty(T.load_fail, errText(e), html`<button class="btn" data-act="rerender">${T.retry}</button>`).s;
      }
    },
  };

  const feed = { page: 0 };
  async function loadFeed(live) {
    try {
      const data = await api(`news/?page=${feed.page + 1}`);
      if (live && !live() || !$('#feed')) return;
      feed.page++;
      $('#feed').insertAdjacentHTML('beforeend', html`${data.items.map(newsCard)}`.s);
      $('#feed-more').innerHTML = data.has_more ? html`<button class="btn alt" style="margin-top:12px" data-act="feed">${T.read_more}</button>`.s : '';
    } catch (e) {
      if ($('#feed-more')) $('#feed-more').innerHTML = html`<p class="muted" style="margin:12px 0">${errText(e)}</p><button class="btn alt" data-act="feed">${T.retry}</button>`.s;
    }
  }

  const matchText = (p, q) => {
    const hay = `${p.title} ${p.specs.join(' ')} ${S.categories[p.category] || ''}`.toLowerCase();
    return q.toLowerCase().split(/\s+/).every(w => hay.includes(w));
  };

  function drawCatalog() {
    const count = (key, val) => S.products.filter(p => (key === 'cat' ? !filter.platform || p.platform === filter.platform : !filter.cat || p.category === filter.cat) && (!val || p[key === 'cat' ? 'category' : 'platform'] === val)).length;
    const chips = (key, dict, all) => html`<div class="scroller">${['', ...Object.keys(dict)].map(k => { const n = count(key, k); return (n > 0 || filter[key] === k) && html`<button class="chip" data-act="filter" data-key="${key}" data-val="${k}" aria-pressed="${filter[key] === k}">${k ? dict[k] : all}<small>${n}</small></button>`; })}</div>`;
    const keep = $$('#filters .scroller').map(s => s.scrollLeft);
    $('#filters').innerHTML = html`${chips('cat', S.categories, T.any_body)}${chips('platform', S.platforms, T.any_platform)}`.s;
    $$('#filters .scroller').forEach((s, i) => { s.scrollLeft = keep[i] || 0; });

    let list = S.products.filter(p => (!filter.cat || p.category === filter.cat) && (!filter.platform || p.platform === filter.platform) && matchText(p, filter.q.trim()));
    if (filter.sort) list = [...list].sort((a, b) => (!a.price - !b.price) || (filter.sort === 'cheap' ? a.price - b.price : b.price - a.price));
    $('#list').innerHTML = list.length
      ? html`<div class="list-head"><span class="muted">${T.models(list.length)}</span><select data-sort aria-label="${T.sort}">${['', 'cheap', 'rich'].map(k => html`<option value="${k}" ${filter.sort === k && raw('selected')}>${T['sort_' + (k || 'default')]}</option>`)}</select></div><div class="stack">${list.map(card)}</div>`.s
      : empty(T.nothing, T.nothing_hint, html`<button class="btn alt" data-act="reset">${T.reset}</button>`).s;
  }

  function drawLease() {
    const p = byId(lease.id);
    if (!p || !$('#lease-result')) return;
    const c = calc(p.price, lease.down, lease.term);
    let left = c.fin;
    const plan = Array.from({ length: c.term }, (_, i) => {
      const interest = Math.round(left * c.mr), main = c.monthly - interest;
      left -= main;
      return html`<tr><td>${i + 1}</td><td>${group(main)}</td><td>${group(interest)}</td><td>${group(Math.max(left, 0))}</td></tr>`;
    });
    const open = $('#plan') && $('#plan').open;
    $('#lease-result').innerHTML = html`<div class="result" aria-live="polite"><span>${T.monthly}</span><strong class="num">${group(c.monthly)} <small>${T.currency}</small></strong>
      ${rows([[T.r_price, money(c.price)], [T.r_down, `${money(c.downSum)}`], [T.r_fin, money(c.fin)], [T.r_rate, `${(c.rate * 100).toFixed(1).replace('.0', '').replace('.', lang === 'en' ? '.' : ',')}% ${T.per_year}`], [T.r_total, money(c.total)]])}</div>
      ${c.down === 0 && html`<p class="muted" style="margin-top:10px">${T.collateral}</p>`}
      <details id="plan" style="margin-top:12px" ${open && raw('open')}><summary>${T.schedule}${icon('down')}</summary><div class="details-body"><table class="sched num"><thead><tr><th>${T.sch_month}</th><th>${T.sch_main}</th><th>${T.sch_int}</th><th>${T.sch_left}</th></tr></thead><tbody>${plan}</tbody></table></div></details>`.s;
  }

  // ── Шторка выбора ────────────────────────────────────────────────────────

  let sheetOpener = null;
  function openSheet(head, draw) {
    sheetOpener = document.activeElement;
    sheet.innerHTML = html`<div class="sheet-box" role="dialog" aria-modal="true" aria-label="${head}"><div class="sheet-head"><div><h2>${head}</h2><button class="x" data-act="close-sheet" aria-label="${T.close}">${icon('x')}</button></div>
      <label class="search">${icon('search')}<input class="input" type="search" placeholder="${head}" aria-label="${head}"></label></div><div class="sheet-list"></div></div>`.s;
    const input = $('input', sheet), list = $('.sheet-list', sheet);
    const redraw = () => { list.innerHTML = out(draw(input.value.trim())) || html`<p class="muted">${T.nothing}</p>`.s; };
    input.addEventListener('input', redraw);
    redraw();
    sheet.hidden = false;
    document.body.style.overflow = 'hidden';
    $('.x', sheet).focus({ preventScroll: true });
    if (since('6.1')) tg.BackButton.show();
  }
  function closeSheet() {
    if (sheet.hidden) return;
    sheet.hidden = true; sheet.innerHTML = '';
    document.body.style.overflow = '';
    if (since('6.1') && isTab(parseHash().name)) tg.BackButton.hide();
    if (sheetOpener && sheetOpener.isConnected) sheetOpener.focus({ preventScroll: true });
  }
  const pickCard = (act, id, media, b, small) => html`<button class="pick" data-act="${act}" data-id="${id}">${media}<span><b>${b}</b><small class="num">${small}</small></span><em></em></button>`;

  // Перерисовка формы без потери введённого
  function rerenderForm(changes) {
    const form = $('form', view), saved = form ? [...form.elements].filter(e => e.name && e.type !== 'file').map(e => [e.name, e.value]) : [];
    const open = form && $('#contact[data-open]', form), y = window.scrollY, days = $('#days') && $('#days').scrollLeft;
    changes();
    const r = parseHash();
    r.q = new URLSearchParams();
    view.innerHTML = out(SCREENS[r.name](r));
    const fresh = $('form', view);
    if (open && !$('#contact[data-open]', fresh)) $('#contact', fresh).outerHTML = contactBlock(true).s;
    saved.forEach(([n, v]) => { if (fresh.elements[n]) fresh.elements[n].value = v; });
    if (days != null && $('#days')) $('#days').scrollLeft = days;
    window.scrollTo(0, y);
  }

  // ── Действия ─────────────────────────────────────────────────────────────

  const press = (el, group_) => $$('[data-act]', group_ || el.parentNode).forEach(b => b.setAttribute('aria-pressed', b === el));

  const ACTIONS = {
    open: el => openUrl(el.dataset.url),
    rerender: () => render(),
    'close-sheet': closeSheet,
    reload: () => location.reload(),
    boot: () => boot(),
    feed: () => loadFeed(),
    hero(el) { heroPlatform = el.dataset.key; $('#hero').outerHTML = heroHtml().s; $(`[data-key="${heroPlatform}"]`).focus({ preventScroll: true }); },

    async lang(el) {
      if (el.dataset.lang === lang) return;
      const prev = lang;
      lang = el.dataset.lang;
      try {
        if (S.user) await api('language/', { language: lang });
        await load();
        render();
      } catch (e) { lang = prev; toast(errText(e)); }
    },

    async fav(el) {
      if (!S.user) return toast(T.guest_note);
      const id = Number(el.dataset.id), on = !S.wishlist.includes(id);
      const paint = v => $$(`.heart[data-id="${id}"]`).forEach(h => { h.setAttribute('aria-pressed', v); h.setAttribute('aria-label', v ? T.fav_remove : T.fav_add); });
      el.disabled = true;
      paint(on);
      try { S.wishlist = (await api('wishlist/', { product_id: id, on })).wishlist; if (parseHash().name === 'profile') render(); }
      catch (e) { paint(!on); toast(errText(e)); }
      el.disabled = false;
    },

    share(el) {
      const p = byId(el.dataset.id), url = `${S.site_url}/${lang === 'uz' ? '' : lang + '/'}products/${p.slug}/`;
      openUrl(`https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(p.title)}`);
    },

    filter(el) { const { key, val } = el.dataset; filter[key] = val; drawCatalog(); const on = $(`#filters [data-key="${key}"][aria-pressed=true]`); if (on) on.focus({ preventScroll: true }); window.scrollTo(0, 0); },
    reset() { Object.assign(filter, { cat: '', platform: '', q: '' }); $('#q').value = ''; drawCatalog(); },
    city(el) { dealerCity = el.dataset.city; const x = $('.scroller', view).scrollLeft; view.innerHTML = out(SCREENS.dealers()); $('.scroller', view).scrollLeft = x; },
    lease(el) { lease[el.dataset.key] = Number(el.dataset.val); press(el); drawLease(); },
    interest(el) { leadForm.interest = el.dataset.key; press(el); },
    offer(el) { offerType = el.dataset.key; press(el); },
    'td-set': el => rerenderForm(() => { drive[el.dataset.key] = el.dataset.val; }),

    'pick-product'() {
      const only = parseHash().name === 'leasing' ? priced() : S.products;
      openSheet(T.choose_model, q => only.filter(p => matchText(p, q)).map(p => pickCard('set-product', p.id, stage(p.image), names(p).short, `${names(p).tag} · ${priceText(p)}`)));
    },
    'set-product'(el) {
      const id = Number(el.dataset.id), screen = parseHash().name;
      closeSheet();
      if (screen === 'leasing') { lease.id = id; $('#lease-model').innerHTML = pickProduct(id).s; drawLease(); }
      else if (screen === 'lead') { const box = $('[data-field=product_id]', view); box.outerHTML = pickProduct(id).s; leadForm.product = id; }
      else rerenderForm(() => { drive.product = id; });
    },
    'pick-dealer'() {
      openSheet(T.choose_dealer, q => {
        const list = S.dealers.filter(d => `${d.name} ${d.city} ${d.address}`.toLowerCase().includes(q.toLowerCase()));
        return [...new Set(list.map(d => d.city))].map(c => html`<h3>${c}</h3>${list.filter(d => d.city === c).map(d => pickCard('set-dealer', d.id, html`<span class="pin">${icon('pin')}</span>`, d.name, d.address || d.phone))}`);
      });
    },
    'set-dealer'(el) { closeSheet(); rerenderForm(() => { drive.dealer = Number(el.dataset.id); }); },

    'contact-edit': () => { $('#contact').outerHTML = contactBlock(true).s; $('#contact input').focus(); },
    'share-phone'() {
      tg.requestContact(async (ok, res) => {
        if (!ok) return;
        let phone = res && res.responseUnsafe && res.responseUnsafe.contact && res.responseUnsafe.contact.phone_number;
        if (!phone) {          // номер пришёл только боту — он уже сохраняет его в профиль
          await new Promise(r => setTimeout(r, 1200));
          try { phone = (await api('bootstrap/')).user.phone; } catch (e) { /* введёт вручную */ }
        }
        const input = $('[name=phone]', view);
        if (phone && input) input.value = prettyPhone('+' + String(phone).replace(/\D/g, ''));
      });
    },

    async 'td-cancel'(el) {
      if (!await ask(T.td_cancel_q)) return;
      el.disabled = true;
      try { applyMe(await api('test-drive/cancel/', { id: Number(el.dataset.id) })); toast(T.td_cancelled); render(); }
      catch (e) { el.disabled = false; toast(errText(e)); }
    },
  };

  const FORMS = {
    lead: f => submit(f, 'lead/', { interest: leadForm.interest, product_id: leadForm.product, comment: f.elements.comment.value, ...readContact(f) }, () => go('done/lead', true)),
    leasing: f => submit(f, 'leasing/', { product_id: lease.id, down: lease.down, term: lease.term, ...readContact(f) }, () => go('done/leasing', true)),
    testdrive: f => submit(f, 'test-drive/', { product_id: drive.product, dealer_id: drive.dealer, date: drive.date, time: drive.time, ...readContact(f) },
      () => { Object.assign(drive, { product: null, dealer: null, date: null, time: null }); go('done/td', true); }),
    profile: f => submit(f, 'profile/', readContact(f), () => { toast(T.saved); back(); }),
    partner(f) {
      const body = new FormData();
      ['full_name', 'company', 'contact'].forEach(k => body.append(k, f.elements[k].value));
      body.append('offer_type', offerType);
      if (partnerFile) {
        if (partnerFile.size > 10 * 1024 * 1024) return showError(f, { error: 'file_size', field: 'file' });
        body.append('file', partnerFile);
      }
      submit(f, 'partner/', body, () => { offerType = ''; go('done/partner', true); });
    },
  };

  document.addEventListener('click', e => {
    if (e.target === sheet) return closeSheet();
    const act = e.target.closest('[data-act]');
    if (act) { e.preventDefault(); haptic(); return ACTIONS[act.dataset.act](act); }
    const a = e.target.closest('a[href]');
    if (a) {
      const href = a.getAttribute('href');
      if (href.startsWith('#/')) { e.preventDefault(); haptic(); return a.hasAttribute('data-tab') ? goTab(href.slice(2)) : go(href.slice(2)); }
      if (/^(https?:|\/)/.test(href)) { e.preventDefault(); openUrl(href); }
      return;
    }
    // картинка карточки ведёт туда же, куда и текст
    const c = e.target.closest('.card');
    if (c) go($('a', c).getAttribute('href').slice(2));
  });
  document.addEventListener('submit', e => { e.preventDefault(); if (document.activeElement) document.activeElement.blur(); FORMS[e.target.dataset.form](e.target); });
  document.addEventListener('input', e => { if (e.target.id === 'q') { filter.q = e.target.value; drawCatalog(); } });
  document.addEventListener('change', e => {
    if (e.target.matches('[data-sort]')) { filter.sort = e.target.value; drawCatalog(); }
    if (e.target.type === 'file') { partnerFile = e.target.files[0] || null; $('#file-name').textContent = partnerFile ? partnerFile.name : T.p_file_choose; }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); });

  // ── Запуск ───────────────────────────────────────────────────────────────

  const I18N = window.MINIAPP_I18N;
  async function load() {
    S = await api('bootstrap/');
    lang = S.lang; T = I18N[lang];
    document.documentElement.lang = lang;
  }

  async function boot() {
    const tgLang = ((tg && tg.initDataUnsafe && tg.initDataUnsafe.user || {}).language_code || navigator.language || 'ru').slice(0, 2);
    T = I18N[tgLang] || I18N.ru;
    if (!initData && !lang) lang = I18N[tgLang] ? tgLang : 'ru';    // в Telegram язык берём из профиля
    try { await load(); } catch (e) {
      const key = e.error === 'maintenance' ? 'maintenance' : e.error === 'auth_expired' ? 'expired' : 'load_fail';
      if (!e.error) console.error(e);
      view.innerHTML = empty(T[key], T[key + '_sub'], html`<button class="btn" data-act="boot">${T.retry}</button>`).s;
      return;
    }
    const start = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param || '';
    const m = start.match(/^product_(\d+)$/);
    if (m && !location.hash.startsWith('#/')) history.replaceState(null, '', `#/product/${m[1]}`);
    render();
  }

  if (tg) {
    tg.ready(); tg.expand();
    tg.onEvent('themeChanged', applyTheme);
    if (since('6.1')) tg.BackButton.onClick(back);
  }
  applyTheme();
  boot();
})();

/* @ds-bundle: {"format":4,"namespace":"Plannita","components":[{"name":"Button"},{"name":"ChoiceCard"},{"name":"UploadBox"},{"name":"OrderBump"}]} */
(function () {
  var SVGNS = 'http://www.w3.org/2000/svg';
  var HEART = 'M17 29 C6 21 1 15 1 9 C1 4 5 1 9.5 1 C13 1 15.5 3 17 6 C18.5 3 21 1 24.5 1 C29 1 33 4 33 9 C33 15 28 21 17 29 Z';
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function svg(w, h, vb, paths) {
    var s = document.createElementNS(SVGNS, 'svg');
    s.setAttribute('width', w); s.setAttribute('height', h); s.setAttribute('viewBox', vb);
    s.setAttribute('aria-hidden', 'true');
    paths.forEach(function (p) {
      var n = document.createElementNS(SVGNS, 'path');
      Object.keys(p).forEach(function (k) { n.setAttribute(k, p[k]); });
      s.appendChild(n);
    });
    return s;
  }
  function heart(size, color) { return svg(size, Math.round(size * 30 / 34), '0 0 34 30', [{ d: HEART, fill: color || 'var(--heart)' }]); }
  function check() { return svg(14, 14, '0 0 14 14', [{ d: 'M3 7.5 L6 10.5 L11 4', fill: 'none', stroke: '#fff', 'stroke-width': '2.2', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }]); }
  function upload() { return svg(40, 40, '0 0 24 24', [{ d: 'M12 16 V5 M7 10 l5 -5 l5 5 M5 19 h14', fill: 'none', stroke: 'var(--brand-strong)', 'stroke-width': '2', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }]); }

  function Button(props) {
    props = props || {};
    var b = el('button', 'pl-btn pl-btn--' + (props.variant || 'primary'), props.label || 'Continuar');
    b.type = props.type || 'button';
    if (props.disabled) b.disabled = true;
    if (props.onClick) b.addEventListener('click', props.onClick);
    return b;
  }

  function ChoiceCard(props) {
    props = props || {};
    var c = el('button', 'pl-choice');
    c.type = 'button';
    c.setAttribute('aria-pressed', props.selected ? 'true' : 'false');
    var art = el('span', 'pl-choice__art');
    art.style.background = props.color || 'var(--brand-tint)';
    if (props.art) art.appendChild(props.art); else art.appendChild(heart(28, 'var(--brand)'));
    var ck = el('span', 'pl-choice__check'); ck.appendChild(check());
    c.appendChild(ck);
    c.appendChild(art);
    c.appendChild(el('span', 'pl-choice__title', props.title || 'Estudos'));
    if (props.hint) c.appendChild(el('span', 'pl-choice__hint', props.hint));
    c.addEventListener('click', function () {
      var on = c.getAttribute('aria-pressed') !== 'true';
      c.setAttribute('aria-pressed', on ? 'true' : 'false');
      if (props.onChange) props.onChange(on);
    });
    return c;
  }

  var UPLOAD_MSG = { done: 'Tudo certo! Fotos enviadas.', error: 'Essa foto ficou escura demais. Tenta outra com mais luz?' };
  function UploadBox(props) {
    props = props || {};
    var state = props.state || 'empty';
    var u = el('label', 'pl-upload');
    u.setAttribute('data-state', state);
    u.appendChild(upload());
    u.appendChild(el('span', 'pl-upload__title', props.title || 'Solte as fotos aqui'));
    u.appendChild(el('span', 'pl-upload__hint', props.hint || 'ou toque para escolher · até 5 fotos, JPG ou PNG'));
    var msg = props.message || UPLOAD_MSG[state];
    if (msg) u.appendChild(el('span', 'pl-upload__msg', msg));
    var input = el('input'); input.type = 'file'; input.accept = props.accept || 'image/*'; input.multiple = props.multiple !== false;
    input.style.position = 'absolute'; input.style.opacity = '0'; input.style.width = '1px'; input.style.height = '1px';
    if (props.onFiles) input.addEventListener('change', function () { props.onFiles(input.files); });
    u.appendChild(input);
    return u;
  }

  function OrderBump(props) {
    props = props || {};
    var box = el('div', 'pl-bump');
    box.setAttribute('data-checked', props.checked ? 'true' : 'false');
    var body = el('div', 'pl-bump__body');
    var th = el('div', 'pl-bump__thumb'); th.appendChild(props.thumb || heart(30));
    var info = el('div');
    info.appendChild(el('div', 'pl-bump__name', props.name || 'Figurinhas extras com fotos'));
    var pr = el('div', 'pl-bump__prices');
    if (props.oldPrice) pr.appendChild(el('span', 'pl-bump__old', props.oldPrice));
    pr.appendChild(el('span', 'pl-bump__new', props.price || 'R$ 9,90'));
    if (props.badge) pr.appendChild(el('span', 'pl-bump__badge', props.badge));
    info.appendChild(pr);
    if (props.description) info.appendChild(el('div', 'pl-bump__desc', props.description));
    body.appendChild(th); body.appendChild(info);
    var tg = el('label', 'pl-bump__toggle');
    var cb = el('input'); cb.type = 'checkbox'; cb.checked = !!props.checked;
    cb.addEventListener('change', function () {
      box.setAttribute('data-checked', cb.checked ? 'true' : 'false');
      if (props.onChange) props.onChange(cb.checked);
    });
    tg.appendChild(cb); tg.appendChild(el('span', null, props.cta || 'Quero adicionar'));
    box.appendChild(body); box.appendChild(tg);
    return box;
  }

  window.Plannita = { Button: Button, ChoiceCard: ChoiceCard, UploadBox: UploadBox, OrderBump: OrderBump, heart: heart };
})();

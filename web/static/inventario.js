const byId = id => document.getElementById(id);
const form = byId('sku-form');
const fields = form.elements;
const categorySearch = fields.categoria;
const categoryOptions = byId('category-options');
const categories = [];
let activeCategory = -1;
const weeks = ['venta_0', 'venta_1', 'venta_2', 'venta_3'];
const batch = new Map();
const number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 });
let checking = false;
let batchVersion = 0;
let formVersion = 0;
let batchAlerts = [];

function categoryKey(value) {
  return value.trim().normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('es');
}

const categoryIcons = {
  'adhesivos y selladores': 'drop',
  cerrajeria: 'tool',
  construccion: 'layers',
  electricidad: 'bolt',
  griferia: 'drop',
  'herramientas electricas': 'bolt',
  'herramientas manuales': 'tool',
  iluminacion: 'bolt',
  jardineria: 'leaf',
  pintura: 'drop',
  plomeria: 'drop',
  'seguridad industrial': 'check',
  tornilleria: 'tool',
};

function validateCategory(showError = false) {
  const query = categoryKey(categorySearch.value);
  const match = categories.find(name => categoryKey(name) === query);
  const error = match ? '' : 'Selecciona una categoría de la lista.';
  categorySearch.setCustomValidity(query ? error : '');
  byId('category-error').textContent = showError ? error : '';
  if (showError && error) categorySearch.setAttribute('aria-invalid', 'true');
  else categorySearch.removeAttribute('aria-invalid');
  return match;
}

function closeCategories() {
  byId('category-popup').hidden = true;
  categorySearch.setAttribute('aria-expanded', 'false');
  categorySearch.removeAttribute('aria-activedescendant');
  activeCategory = -1;
  byId('category-toggle').setAttribute('aria-label', 'Mostrar categorías');
}

function chooseCategory(name) {
  categorySearch.value = name;
  validateCategory();
  closeCategories();
}

function showCategories(query = '') {
  const key = categoryKey(query);
  const selected = categoryKey(categorySearch.value);
  const options = categories.filter(name => categoryKey(name).includes(key)).map((name, index) => {
    const option = element('li', name);
    option.prepend(icon(categoryIcons[categoryKey(name)] || 'box'));
    if (categoryKey(name) === selected) option.append(icon('check'));
    option.id = `category-option-${index}`;
    option.setAttribute('role', 'option');
    option.setAttribute('aria-selected', String(categoryKey(name) === selected));
    option.addEventListener('mousedown', event => event.preventDefault());
    option.addEventListener('click', () => chooseCategory(name));
    return option;
  });
  categoryOptions.replaceChildren(...options);
  byId('category-empty').hidden = options.length > 0;
  byId('category-popup').hidden = false;
  categorySearch.setAttribute('aria-expanded', 'true');
  byId('category-toggle').setAttribute('aria-label', 'Ocultar categorías');
  categorySearch.removeAttribute('aria-activedescendant');
  activeCategory = -1;
}

categorySearch.addEventListener('focus', () => showCategories());
byId('category-toggle').addEventListener('mousedown', event => event.preventDefault());
byId('category-toggle').addEventListener('click', () => {
  if (byId('category-popup').hidden) {
    categorySearch.focus();
    showCategories();
  } else {
    closeCategories();
  }
});
categorySearch.addEventListener('click', () => {
  if (byId('category-popup').hidden) showCategories();
});
categorySearch.addEventListener('input', () => {
  validateCategory();
  showCategories(categorySearch.value);
});
categorySearch.addEventListener('blur', () => {
  const match = validateCategory(Boolean(categorySearch.value));
  if (match) categorySearch.value = match;
  closeCategories();
});
categorySearch.addEventListener('invalid', () => validateCategory(true));
categorySearch.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !byId('category-popup').hidden) {
    event.preventDefault();
    closeCategories();
  } else if (event.key === 'Enter' && activeCategory >= 0) {
    event.preventDefault();
    chooseCategory(categoryOptions.children[activeCategory].textContent);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    if (byId('category-popup').hidden) showCategories();
    const options = categoryOptions.children;
    if (!options.length) return;
    options[activeCategory]?.classList.remove('option-active');
    const direction = event.key === 'ArrowDown' ? 1 : -1;
    activeCategory = activeCategory < 0 && direction < 0
      ? options.length - 1
      : (activeCategory + direction + options.length) % options.length;
    const option = options[activeCategory];
    option.classList.add('option-active');
    categorySearch.setAttribute('aria-activedescendant', option.id);
    option.scrollIntoView({ block: 'nearest' });
  }
});

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function icon(name) {
  const namespace = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(namespace, 'svg');
  const use = document.createElementNS(namespace, 'use');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  use.setAttribute('href', `/static/icons.svg#${name}`);
  svg.append(use);
  return svg;
}

function enhanceSelect(select) {
  const control = element('div', '', 'picker-control');
  const trigger = element('button', '', 'picker-trigger');
  const value = element('span', '', 'picker-value');
  const list = element('ul', '', 'picker-list');
  const error = element('p', '', 'field-error');
  const label = byId(`${select.id}-label`);
  let active = 0;

  trigger.type = 'button';
  trigger.id = `${select.id}-trigger`;
  value.id = `${select.id}-value`;
  list.id = `${select.id}-options`;
  error.id = `${select.id}-error`;
  list.hidden = true;
  label.htmlFor = trigger.id;
  trigger.setAttribute('role', 'combobox');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', list.id);
  trigger.setAttribute('aria-labelledby', `${label.id} ${value.id}`);
  trigger.setAttribute('aria-describedby', error.id);
  if (select.required) trigger.setAttribute('aria-required', 'true');
  list.setAttribute('role', 'listbox');
  list.setAttribute('aria-labelledby', label.id);
  error.setAttribute('aria-live', 'polite');

  const choices = [...select.options].filter(option => !select.required || option.value);
  const rows = choices.map((option, index) => {
    const row = element('li', option.textContent);
    row.id = `${select.id}-option-${index}`;
    row.setAttribute('role', 'option');
    row.prepend(icon(option.dataset.icon));
    row.addEventListener('mousedown', event => event.preventDefault());
    row.addEventListener('click', () => choose(index));
    list.append(row);
    return row;
  });

  function sync() {
    const selected = select.selectedOptions[0];
    value.replaceChildren(icon(selected.dataset.icon), selected.textContent);
    for (const [index, row] of rows.entries()) {
      row.setAttribute('aria-selected', String(choices[index] === selected));
    }
    trigger.removeAttribute('aria-invalid');
    error.textContent = '';
  }

  function highlight(index) {
    rows[active].classList.remove('option-active');
    active = index;
    rows[active].classList.add('option-active');
    trigger.setAttribute('aria-activedescendant', rows[active].id);
    rows[active].scrollIntoView({ block: 'nearest' });
  }

  function open() {
    list.hidden = false;
    trigger.setAttribute('aria-expanded', 'true');
    highlight(Math.max(0, choices.indexOf(select.selectedOptions[0])));
  }

  function close() {
    list.hidden = true;
    trigger.setAttribute('aria-expanded', 'false');
    trigger.removeAttribute('aria-activedescendant');
  }

  function choose(index) {
    select.value = choices[index].value;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    close();
  }

  trigger.addEventListener('click', () => list.hidden ? open() : close());
  trigger.addEventListener('blur', close);
  trigger.addEventListener('keydown', event => {
    const { key } = event;
    if (key === 'ArrowDown' || key === 'ArrowUp') {
      event.preventDefault();
      if (list.hidden) open();
      else highlight((active + (key === 'ArrowDown' ? 1 : -1) + rows.length) % rows.length);
    } else if (!list.hidden && (key === 'Enter' || key === ' ')) {
      event.preventDefault();
      choose(active);
    } else if (!list.hidden && (key === 'Home' || key === 'End')) {
      event.preventDefault();
      highlight(key === 'Home' ? 0 : rows.length - 1);
    } else if (!list.hidden && key === 'Escape') {
      event.preventDefault();
      close();
    }
  });
  select.addEventListener('change', sync);
  select.addEventListener('invalid', event => {
    event.preventDefault();
    trigger.setAttribute('aria-invalid', 'true');
    error.textContent = 'Selecciona una opción.';
    if (!document.activeElement.matches(':invalid')) trigger.focus();
  });

  control.append(trigger, list);
  trigger.append(value, icon('chevron'));
  select.after(control, error);
  select.hidden = true;
  sync();
  return sync;
}

const syncRotation = enhanceSelect(byId('rotation'));
const syncPriority = enhanceSelect(byId('priority'));

const weekDate = byId('week-date');
const weekTrigger = byId('week-trigger');
const calendar = byId('week-calendar');
const calendarDates = byId('calendar-dates');
const fullDate = new Intl.DateTimeFormat('es-PE', { dateStyle: 'full' });
const monthTitle = new Intl.DateTimeFormat('es-PE', { month: 'long', year: 'numeric' });
let activeDate;

function dateValue(date) {
  const pad = value => String(value).padStart(2, '0');
  return `${String(date.getFullYear()).padStart(4, '0')}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function syncWeek() {
  byId('week-value').textContent = weekDate.value
    ? fullDate.format(new Date(`${weekDate.value}T12:00:00`))
    : 'Elegir fecha';
  byId('week-error').textContent = '';
  weekTrigger.removeAttribute('aria-invalid');
}

function renderCalendar(focusDay = false) {
  const year = activeDate.getFullYear();
  const month = activeDate.getMonth();
  const first = new Date(year, month, 1);
  const count = new Date(year, month + 1, 0).getDate();
  const today = dateValue(new Date());
  const cells = [];
  byId('calendar-caption').textContent = monthTitle.format(first);
  for (let index = 0; index < (first.getDay() + 6) % 7; index += 1) {
    const space = element('span', '');
    space.setAttribute('aria-hidden', 'true');
    cells.push(space);
  }
  for (let day = 1; day <= count; day += 1) {
    const date = new Date(year, month, day);
    const value = dateValue(date);
    const button = element('button', String(day), 'calendar-day');
    button.type = 'button';
    button.tabIndex = day === activeDate.getDate() ? 0 : -1;
    button.setAttribute('aria-label', fullDate.format(date));
    button.setAttribute('aria-pressed', String(value === weekDate.value));
    if (value === today) button.setAttribute('aria-current', 'date');
    button.addEventListener('click', () => {
      weekDate.value = value;
      syncWeek();
      closeCalendar(true);
    });
    cells.push(button);
  }
  calendarDates.replaceChildren(...cells);
  if (focusDay) calendarDates.querySelector('[tabindex="0"]').focus();
}

function moveMonth(offset) {
  const next = new Date(activeDate.getFullYear(), activeDate.getMonth() + offset, 1);
  if (next.getFullYear() < 100 || next.getFullYear() > 9999) return;
  const last = new Date(next.getFullYear(), next.getMonth() + 1, 0).getDate();
  next.setDate(Math.min(activeDate.getDate(), last));
  activeDate = next;
  renderCalendar();
}

function closeCalendar(restoreFocus = false) {
  if (!calendar.open) return;
  calendar.close();
  weekTrigger.setAttribute('aria-expanded', 'false');
  if (restoreFocus) weekTrigger.focus();
}

if (typeof calendar.show === 'function') {
  weekDate.hidden = true;
  weekTrigger.hidden = false;
  byId('week-label').htmlFor = weekTrigger.id;
  weekTrigger.addEventListener('click', () => {
    if (calendar.open) {
      closeCalendar(true);
      return;
    }
    activeDate = weekDate.value ? new Date(`${weekDate.value}T12:00:00`) : new Date();
    renderCalendar();
    calendar.show();
    weekTrigger.setAttribute('aria-expanded', 'true');
    calendarDates.querySelector('[tabindex="0"]').focus();
  });
  byId('calendar-close').addEventListener('click', () => closeCalendar(true));
  byId('calendar-prev').addEventListener('click', () => moveMonth(-1));
  byId('calendar-next').addEventListener('click', () => moveMonth(1));
  byId('calendar-today').addEventListener('click', () => {
    activeDate = new Date();
    renderCalendar(true);
  });
  calendar.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    closeCalendar(true);
  });
  const dismissOutside = event => {
    if (!weekTrigger.parentElement.contains(event.target)) closeCalendar();
  };
  document.addEventListener('pointerdown', dismissOutside);
  document.addEventListener('focusin', dismissOutside);
  weekDate.addEventListener('invalid', event => {
    event.preventDefault();
    weekTrigger.setAttribute('aria-invalid', 'true');
    byId('week-error').textContent = 'Elige una fecha de inicio.';
    if (!document.activeElement.matches(':invalid, [aria-invalid="true"]')) weekTrigger.focus();
  });
  calendarDates.addEventListener('keydown', event => {
    const offsets = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
    const offset = offsets[event.key];
    if (!offset) return;
    event.preventDefault();
    const next = new Date(activeDate);
    next.setDate(next.getDate() + offset);
    if (next.getFullYear() < 100 || next.getFullYear() > 9999) return;
    activeDate = next;
    renderCalendar(true);
  });
}

function status(id, message, error = false) {
  const node = byId(id);
  node.textContent = message;
  node.classList.toggle('error', error);
}

async function request(path, body) {
  const options = body === undefined ? undefined : {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  if (!response.ok) {
    if (response.status === 422) {
      const result = await response.json();
      throw new Error(result.detail.map(issue => issue.msg).join(' • '));
    }
    throw new Error(`El servidor respondió con HTTP ${response.status}. Intenta de nuevo.`);
  }
  return response.json();
}

function readProduct() {
  const category = validateCategory();
  if (category) categorySearch.value = category;
  fields.sku.value = fields.sku.value.trim();
  for (const key of ['lead_time_dias', 'precio_unitario']) {
    const input = fields[key];
    input.setCustomValidity(input.valueAsNumber === 0 ? 'Ingresa un valor mayor que cero.' : '');
  }
  if (!form.reportValidity()) return null;
  const item = {};
  for (const [key, value] of new FormData(form)) {
    const input = fields[key];
    item[key] = input.type === 'number' ? input.valueAsNumber : value;
  }
  item.margen /= 100;
  item.ventas_ultimas_4_semanas = weeks.map(key => item[key]);
  for (const key of weeks) delete item[key];
  return item;
}

function showPrediction(item) {
  const values = [
    ['Demanda prevista', item.demanda_semanal_prevista, 'un.'],
    ['Demanda durante la espera', item.demanda_durante_lead_time, 'un.'],
    ['Stock de seguridad', item.stock_seguridad, 'un.'],
    ['Cobertura de stock', item.cobertura_dias, 'días'],
  ];
  const metrics = element('div', '', 'metrics');
  for (const [label, value, unit] of values) {
    const block = element('div', '', 'metric');
    block.append(element('span', label, 'muted'), element('strong', value === null ? 'Sin estimación' : `${number.format(value)} ${unit}`));
    metrics.append(block);
  }
  const notice = element('div', '', item.alerta.hay_alerta ? 'notice warning' : 'notice');
  const noticeTitle = element('strong', item.alerta.hay_alerta ? `Prioridad ${item.alerta.prioridad}` : 'Stock suficiente');
  noticeTitle.prepend(icon(item.alerta.hay_alerta ? 'bell' : 'check'));
  notice.append(noticeTitle, element('p', item.alerta.mensaje));
  const title = element('h3', item.sku);
  title.tabIndex = -1;
  const comparison = element('div', '', 'stock-comparison');
  comparison.append(element('h4', 'Stock frente al punto de reorden'));
  const scale = Math.max(item.stock_actual, item.punto_reorden, 1);
  for (const [label, value] of [['Stock actual', item.stock_actual], ['Punto de reorden', item.punto_reorden]]) {
    const row = element('div', '', 'stock-row');
    const caption = element('div', '', 'stock-value');
    caption.append(element('span', label, 'muted'), element('strong', `${number.format(value)} un.`));
    const track = element('span', '', 'stock-track');
    track.setAttribute('aria-hidden', 'true');
    const bar = element('span', '', 'stock-bar');
    bar.style.width = `${100 * (value / scale)}%`;
    track.append(bar);
    row.append(caption, track);
    comparison.append(row);
  }
  byId('prediction').replaceChildren(title, notice, comparison, metrics);
  title.focus();
}

function renderBatch() {
  byId('count').textContent = `${batch.size} SKU`;
  byId('batch-empty').hidden = batch.size > 0;
  byId('check').disabled = checking || batch.size === 0;
  const entries = Array.from(batch.values(), item => {
    const entry = element('li', '');
    const remove = element('button', 'Quitar', 'secondary');
    remove.prepend(icon('close'));
    remove.type = 'button';
    remove.setAttribute('aria-label', `Quitar ${item.sku}`);
    remove.onclick = () => {
      batch.delete(item.sku);
      batchChanged();
      (byId('batch').querySelector('button') || byId('add')).focus();
    };
    entry.append(element('span', `${item.sku} · ${item.categoria}`), remove);
    return entry;
  });
  byId('batch').replaceChildren(...entries);
}

function batchChanged() {
  batchVersion += 1;
  showBatchAlerts([]);
  status('batch-status', '');
  renderBatch();
}

function visibleAlerts() {
  const priority = byId('priority').value;
  return priority ? batchAlerts.filter(item => item.alerta.prioridad === priority) : batchAlerts;
}

function showBatchAlerts(alerts) {
  batchAlerts = alerts;
  byId('priority').value = '';
  syncPriority();
  byId('alert-tools').hidden = alerts.length === 0;
  renderAlerts();
}

function renderAlerts() {
  const alerts = visibleAlerts();
  const rows = alerts.map(item => {
    const row = element('li', '');
    row.append(element('strong', `${item.sku} · Prioridad ${item.alerta.prioridad}`),
      element('p', item.alerta.mensaje, 'muted'));
    return row;
  });
  byId('alerts').replaceChildren(...rows);
  byId('export-alerts').disabled = alerts.length === 0;
  status('filter-status', batchAlerts.length && !alerts.length ? 'No hay alertas con esta prioridad.' : '');
}

function csvCell(value) {
  const text = String(value);
  const safe = /^[\s\uFEFF]*[=+\-@]/u.test(text) ? `'${text}` : text;
  return `"${safe.replaceAll('"', '""')}"`;
}

byId('priority').addEventListener('change', renderAlerts);
byId('export-alerts').addEventListener('click', () => {
  const headers = ['SKU', 'Categoría', 'Prioridad', 'Demanda prevista', 'Stock actual', 'Punto de reorden', 'Mensaje'];
  const rows = visibleAlerts().map(item => [
    item.sku, item.categoria, item.alerta.prioridad, item.demanda_semanal_prevista,
    item.stock_actual, item.punto_reorden, item.alerta.mensaje,
  ]);
  const csv = [headers, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'machinel-alertas.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

byId('clear-form').addEventListener('click', () => {
  formVersion += 1;
  form.reset();
  closeCalendar();
  syncRotation();
  syncWeek();
  closeCategories();
  validateCategory();
  for (const field of form.elements) field.setCustomValidity?.('');
  byId('prediction').replaceChildren();
  status('prediction-status', 'Introduce los datos de un producto o carga el ejemplo para empezar.');
  status('form-status', 'Formulario limpio.');
  fields.sku.focus();
});

form.addEventListener('input', event => {
  if (event.target !== categorySearch) event.target.setCustomValidity?.('');
});
form.addEventListener('submit', async event => {
  event.preventDefault();
  const item = readProduct();
  if (!item || byId('predict').disabled) return;
  const version = formVersion;
  byId('predict').disabled = true;
  byId('predict').setAttribute('aria-busy', 'true');
  byId('prediction').replaceChildren();
  status('prediction-status', 'Calculando el pronóstico…');
  try {
    const result = await request('/predecir', item);
    if (version !== formVersion) return;
    showPrediction(result);
    status('prediction-status', '');
  } catch (error) {
    if (version === formVersion) status('prediction-status', error.message, true);
  } finally {
    byId('predict').removeAttribute('aria-busy');
    byId('predict').disabled = false;
  }
});

byId('add').onclick = () => {
  const item = readProduct();
  if (!item) return;
  const exists = batch.has(item.sku);
  if (batch.size >= 1000 && !exists) {
    status('form-status', 'El lote admite hasta 1000 SKU.', true);
    return;
  }
  batch.set(item.sku, item);
  batchChanged();
  status('form-status', exists ? `${item.sku} se actualizó en el lote.` : `${item.sku} se añadió al lote.`);
};

byId('check').onclick = async () => {
  checking = true;
  byId('check').setAttribute('aria-busy', 'true');
  const version = batchVersion;
  renderBatch();
  showBatchAlerts([]);
  status('batch-status', 'Evaluando los productos…');
  try {
    const result = await request('/alertas', { items: [...batch.values()] });
    if (version !== batchVersion) return;
    status('batch-status', result.total_alertas === 0
      ? `Se evaluaron ${result.total_evaluados} SKU. Ninguno requiere reposición.`
      : `SKU evaluados: ${result.total_evaluados}. Con alerta: ${result.total_alertas}.`);
    showBatchAlerts(result.alertas);
  } catch (error) {
    if (version === batchVersion) status('batch-status', error.message, true);
  } finally {
    checking = false;
    byId('check').removeAttribute('aria-busy');
    byId('check').disabled = batch.size === 0;
  }
};

async function initialize() {
  try {
    const health = await request('/salud');
    categories.push(...health.categorias);
    categorySearch.disabled = false;
    byId('category-toggle').disabled = false;
    byId('predict').disabled = false;
    byId('add').disabled = false;
    byId('example').disabled = false;
    const loadExample = async () => {
      const version = formVersion;
      byId('example').disabled = true;
      byId('example').setAttribute('aria-busy', 'true');
      try {
        const spec = await request('/openapi.json');
        if (version !== formVersion) return;
        const example = spec.components.schemas.DatosSKU.example;
        for (const [key, value] of Object.entries(example)) {
          if (fields[key]) {
            fields[key].value = key === 'margen' ? value * 100 : value;
            fields[key].setCustomValidity('');
          }
        }
        chooseCategory(example.categoria);
        syncRotation();
        syncWeek();
        for (const [index, key] of weeks.entries()) fields[key].value = example.ventas_ultimas_4_semanas[index];
        status('form-status', 'Ejemplo cargado. Puedes modificar los datos o calcular la demanda.');
        return true;
      } catch (error) {
        if (version === formVersion) status('form-status', error.message, true);
      } finally {
        byId('example').removeAttribute('aria-busy');
        byId('example').disabled = false;
      }
    };
    byId('example').onclick = loadExample;
    if (new URLSearchParams(location.search).get('ejemplo') === '1' && await loadExample()) {
      form.requestSubmit();
    }
  } catch {
    status('form-status', 'No se pudieron cargar las categorías. Recarga la página para volver a intentar.', true);
  }
}

initialize();

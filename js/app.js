/* Учёт заявок на ремонт оборудования
   Хранение данных — localStorage (ключ "repairRequests").
   Сущность Request: id, title, description, priority, status, createdAt. */

'use strict';

const STORAGE_KEY = 'repairRequests';
const MIN_DESCRIPTION_LENGTH = 10;

const PRIORITY_NAMES = { low: 'Низкий', medium: 'Средний', high: 'Высокий' };
const STATUS_NAMES = { new: 'Новая', done: 'Выполнена' };

const form = document.getElementById('request-form');
const titleInput = document.getElementById('title');
const descInput = document.getElementById('description');
const prioritySelect = document.getElementById('priority');
const searchInput = document.getElementById('search');
const filterSelect = document.getElementById('filter');
const listEl = document.getElementById('request-list');
const emptyEl = document.getElementById('empty-state');
const statsEl = document.getElementById('stats');

let requests = loadRequests();

/* ---------- Хранилище ---------- */

function loadRequests() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const data = raw ? JSON.parse(raw) : [];
    const isValid = Array.isArray(data) && data.every(
      (r) => r && typeof r.title === 'string' && typeof r.description === 'string'
    );
    return isValid ? data : [];
  } catch (e) {
    return [];
  }
}

function saveRequests() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(requests));
}

/* ---------- Вспомогательные функции ---------- */

function formatDate(date) {
  const pad = (n) => String(n).padStart(2, '0');
  return pad(date.getDate()) + '.' + pad(date.getMonth() + 1) + '.' + date.getFullYear() +
         ' ' + pad(date.getHours()) + ':' + pad(date.getMinutes());
}

function getFilteredRequests() {
  const query = searchInput.value.trim().toLowerCase();
  const priority = filterSelect.value;

  return requests
    .filter((r) => priority === 'all' || r.priority === priority)
    .filter((r) => r.title.toLowerCase().includes(query))
    .sort((a, b) => b.id - a.id); // сначала самые новые заявки
}

/* ---------- Отрисовка ---------- */

function createBadge(text, className) {
  const span = document.createElement('span');
  span.className = 'badge ' + className;
  span.textContent = text;
  return span;
}

function createRequestItem(request) {
  const isDone = request.status === 'done';

  const li = document.createElement('li');
  li.className = 'request-item' + (isDone ? ' is-done' : '');

  const top = document.createElement('div');
  top.className = 'item-top';

  const h3 = document.createElement('h3');
  h3.className = 'item-title';
  h3.textContent = request.title;
  top.appendChild(h3);

  const badges = document.createElement('div');
  badges.className = 'badges';
  badges.appendChild(createBadge(PRIORITY_NAMES[request.priority] || request.priority, 'badge-' + request.priority));
  badges.appendChild(createBadge(STATUS_NAMES[request.status] || request.status, 'badge-' + request.status));
  badges.appendChild(createBadge(request.createdAt, 'badge-date'));
  top.appendChild(badges);

  const desc = document.createElement('p');
  desc.className = 'item-desc';
  desc.textContent = request.description;

  const actions = document.createElement('div');
  actions.className = 'item-actions';

  const toggleBtn = document.createElement('button');
  toggleBtn.type = 'button';
  toggleBtn.className = 'btn btn-small';
  toggleBtn.textContent = isDone ? 'Вернуть в работу' : 'Отметить выполненной';
  toggleBtn.addEventListener('click', () => toggleStatus(request.id));

  const deleteBtn = document.createElement('button');
  deleteBtn.type = 'button';
  deleteBtn.className = 'btn btn-small btn-danger';
  deleteBtn.textContent = 'Удалить';
  deleteBtn.addEventListener('click', () => removeRequest(request.id));

  actions.appendChild(toggleBtn);
  actions.appendChild(deleteBtn);

  li.appendChild(top);
  li.appendChild(desc);
  li.appendChild(actions);
  return li;
}

function render() {
  const visible = getFilteredRequests();

  listEl.textContent = '';
  visible.forEach((request) => listEl.appendChild(createRequestItem(request)));

  emptyEl.hidden = visible.length !== 0;
  if (requests.length === 0) {
    emptyEl.textContent = 'Заявок пока нет. Добавьте первую заявку в форме слева.';
  } else if (visible.length === 0) {
    emptyEl.textContent = 'По заданным условиям заявок не найдено.';
  }

  const doneCount = requests.filter((r) => r.status === 'done').length;
  statsEl.textContent = 'Всего: ' + requests.length +
    ' · новых: ' + (requests.length - doneCount) +
    ' · выполнено: ' + doneCount;
}

/* ---------- Валидация ---------- */

function setFieldError(input, errorEl, message) {
  errorEl.textContent = message || '';
  if (message) {
    input.setAttribute('aria-invalid', 'true');
  } else {
    input.removeAttribute('aria-invalid');
  }
}

function validateForm() {
  const title = titleInput.value.trim();
  const description = descInput.value.trim();
  let isValid = true;

  const titleError = document.getElementById('title-error');
  const descError = document.getElementById('description-error');

  if (title === '') {
    setFieldError(titleInput, titleError, 'Введите заголовок заявки.');
    isValid = false;
  } else if (title.length > 100) {
    setFieldError(titleInput, titleError, 'Заголовок не должен превышать 100 символов.');
    isValid = false;
  } else {
    setFieldError(titleInput, titleError, '');
  }

  if (description === '') {
    setFieldError(descInput, descError, 'Введите описание неисправности.');
    isValid = false;
  } else if (description.length < MIN_DESCRIPTION_LENGTH) {
    setFieldError(descInput, descError, 'Описание должно содержать не менее ' + MIN_DESCRIPTION_LENGTH + ' символов.');
    isValid = false;
  } else {
    setFieldError(descInput, descError, '');
  }

  return isValid;
}

/* ---------- Действия ---------- */

function addRequest() {
  if (!validateForm()) {
    return;
  }

  requests.push({
    id: Date.now(),
    title: titleInput.value.trim(),
    description: descInput.value.trim(),
    priority: prioritySelect.value,
    status: 'new',
    createdAt: formatDate(new Date())
  });

  saveRequests();
  form.reset();
  prioritySelect.value = 'medium';
  render();
  titleInput.focus();
}

function toggleStatus(id) {
  const request = requests.find((r) => r.id === id);
  if (!request) return;
  request.status = request.status === 'new' ? 'done' : 'new';
  saveRequests();
  render();
}

function removeRequest(id) {
  requests = requests.filter((r) => r.id !== id);
  saveRequests();
  render();
}

/* ---------- События ---------- */

form.addEventListener('submit', (event) => {
  event.preventDefault();
  addRequest();
});

/* Ошибки исчезают, как только пользователь исправляет поле */
titleInput.addEventListener('input', () => {
  if (titleInput.getAttribute('aria-invalid') === 'true') {
    setFieldError(titleInput, document.getElementById('title-error'), '');
  }
});

descInput.addEventListener('input', () => {
  if (descInput.getAttribute('aria-invalid') === 'true') {
    setFieldError(descInput, document.getElementById('description-error'), '');
  }
});

searchInput.addEventListener('input', render);
filterSelect.addEventListener('change', render);

render();

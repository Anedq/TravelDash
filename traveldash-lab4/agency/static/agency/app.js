"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
const scope = document.body.dataset.cartScope;
const cachePrefix = "traveldash.lab3.cart.";
const key = cachePrefix + scope;
const guestKey = cachePrefix + "guest";
const csrfToken = $('meta[name="csrf-token"]').content;
const rubles = new Intl.NumberFormat("ru-RU", {
  style: "currency", currency: "RUB", minimumFractionDigits: 0, maximumFractionDigits: 2,
});
const date = new Intl.DateTimeFormat("ru-RU", {dateStyle: "medium", timeStyle: "short"});
const price = (value) => rubles.format(Number(value));
const dateLabel = (value) => value ? date.format(new Date(value)) : "—";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function link(text, href, className) {
  const node = element("a", text, className);
  node.href = href;
  return node;
}

async function api(path, method = "GET", data) {
  const options = {method, credentials: "same-origin", headers: {Accept: "application/json"}};
  if (method !== "GET") options.headers["X-CSRFToken"] = csrfToken;
  if (data !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options).catch(() => {
    throw new Error("Сервер недоступен. Проверь, запущено ли приложение.");
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const messages = Object.values(result.errors || {}).flat().map((entry) => entry.message);
    throw new Error(messages.join(" ") || result.error || "Не удалось выполнить запрос.");
  }
  return result;
}

function notice(node, value, success) {
  if (!node) return;
  node.textContent = value;
  node.classList.toggle("success", success);
  node.hidden = !value;
}

let toastTimer;
function toast(value) {
  const box = $("[data-toast]");
  box.textContent = value;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 3800);
}

function readCart() {
  try {
    const stored = JSON.parse(localStorage.getItem(key) || "[]");
    if (!Array.isArray(stored)) return [];
    return stored.slice(0, 50).filter((row) => row && Number.isSafeInteger(row.product_id) &&
      row.product_id > 0 && Number.isInteger(row.quantity) && row.quantity >= 1 && row.quantity <= 8);
  } catch {
    return [];
  }
}

function writeCart(items) {
  try {
    localStorage.setItem(key, JSON.stringify(items.map(({product_id, quantity}) => ({product_id, quantity}))));
  } catch {
    // The database and session still work if the browser disables localStorage.
  }
}

function removeCache(cacheKey) {
  try { localStorage.removeItem(cacheKey); } catch { /* Storage is optional. */ }
}

function showCount(count) {
  $$("[data-cart-count]").forEach((badge) => {
    badge.textContent = count;
    badge.hidden = count === 0;
  });
}

function smallButton(text, label, className) {
  const button = element("button", text, className);
  button.type = "button";
  button.setAttribute("aria-label", label);
  return button;
}

let currentCart;
let cartQueue = Promise.resolve();

function enqueueCart(run) {
  const operation = cartQueue.then(run);
  cartQueue = operation.catch(() => {});
  return operation;
}

function renderCart(state) {
  currentCart = state;
  writeCart(state.items);
  showCount(state.count);
  const area = $("[data-cart-items]");
  if (!area) return;
  area.replaceChildren();
  $("[data-cart-total]").textContent = price(state.total);
  const checkout = $("[data-checkout]");
  if (checkout) checkout.disabled = !state.items.length || state.items.some((item) => !item.available);
  if (!state.items.length) {
    const empty = element("p", "Корзина пуста. ", "subtle");
    empty.append(link("Выбрать тур", "/tours/"));
    area.append(empty);
    return;
  }
  state.items.forEach((item) => {
    const row = element("article", null, "cart-row");
    const details = element("div");
    const title = element("h4");
    title.append(item.available ? link(item.name, item.url) : element("span", item.name));
    details.append(title, element("small", item.available ?
      price(item.price) + " за туриста · " + price(item.subtotal) : "Тур недоступен"));
    const controls = element("div", null, "cart-controls");
    const minus = smallButton("−", "Уменьшить число туристов: " + item.name);
    const plus = smallButton("+", "Увеличить число туристов: " + item.name);
    const remove = smallButton("Удалить", "Удалить из корзины: " + item.name, "remove");
    minus.disabled = item.quantity <= 1 || !item.available;
    plus.disabled = item.quantity >= 8 || !item.available;
    function change(quantity) {
      [minus, plus, remove].forEach((button) => { button.disabled = true; });
      return enqueueCart(async () => {
        try {
          const updated = await api("/api/cart", "PUT", {product_id: item.product_id, quantity});
          renderCart(updated);
          notice($("[data-cart-status]"), "", true);
        } catch (error) {
          renderCart(currentCart);
          notice($("[data-cart-status]"), error.message, false);
        }
      });
    }
    minus.addEventListener("click", () => change(item.quantity - 1));
    plus.addEventListener("click", () => change(item.quantity + 1));
    remove.addEventListener("click", () => change(0));
    controls.append(minus, element("span", item.quantity, "cart-qty"), plus, remove);
    row.append(details, controls);
    area.append(row);
  });
}

const initCart = enqueueCart(async () => {
  const cached = readCart();
  showCount(cached.reduce((sum, item) => sum + item.quantity, 0));
  try {
    let state = await api("/api/cart");
    if (scope === "guest" && !state.initialized && cached.length) {
      state = await api("/api/cart/restore", "POST", {items: cached});
    }
    renderCart(state);
  } catch (error) {
    const area = $("[data-cart-items]");
    if (area) area.replaceChildren(element("p", error.message, "notice"));
  }
});

$$("[data-add-tour]").forEach((button) => {
  button.addEventListener("click", () => {
    button.disabled = true;
    enqueueCart(async () => {
      try {
        const result = await api("/api/cart", "POST", {product_id: Number(button.dataset.addTour), quantity: 1});
        renderCart(result);
        toast("Тур добавлен в корзину.");
      } catch (error) {
        toast(error.message);
      } finally {
        button.disabled = false;
      }
    });
  });
});

const checkout = $("[data-checkout]");
if (checkout) {
  checkout.addEventListener("click", () => {
    checkout.disabled = true;
    enqueueCart(async () => {
      try {
        const result = await api("/api/orders", "POST", {});
        renderCart(result.cart);
        const status = $("[data-cart-status]");
        notice(status, "Заказ №" + result.order.id + " оформлен. ", true);
        status.append(link("Посмотреть в кабинете", "/account/"));
      } catch (error) {
        notice($("[data-cart-status]"), error.message, false);
        checkout.disabled = false;
      }
    });
  });
}

function renderRecords(selector, items, empty, render) {
  const container = $(selector);
  container.replaceChildren(...(items.length ? items.map(render) : [element("p", empty, "subtle")]));
}

function record(heading, summary, caption) {
  const node = element("article");
  node.append(element("h4", heading));
  if (summary) node.append(element("p", summary, "subtle"));
  if (caption) node.append(element("small", caption));
  return node;
}

function refreshActivity() {
  return api("/api/actions").then(({items}) => {
    renderRecords("[data-action-list]", items, "Действий пока нет.", (item) =>
      record(item.label, item.page, dateLabel(item.created_at)));
  }).catch((error) => {
    $("[data-action-list]").replaceChildren(element("p", error.message, "notice"));
  });
}

function refreshFeedback() {
  return api("/api/feedback").then(({items}) => {
    renderRecords("[data-feedback-list]", items, "Обращений пока нет.", (item) =>
      record(item.subject, item.message, item.status_label + (item.rating ? " · " + item.rating + "/5" : "") + " · " + dateLabel(item.created_at)));
  }).catch((error) => {
    $("[data-feedback-list]").replaceChildren(element("p", error.message, "notice"));
  });
}

if ($("[data-account]")) {
  api("/api/profile").then(({profile}) => {
    $("[data-profile-info]").textContent = "Последний вход: " + dateLabel(profile.last_login);
  }).catch((error) => { $("[data-profile-info]").textContent = error.message; });
  refreshActivity();
  refreshFeedback();
  api("/api/orders").then(({items}) => {
    renderRecords("[data-order-list]", items, "Заказов пока нет.", (order) =>
      record("Заказ №" + order.id + " · " + price(order.total),
        order.items.map((item) => item.name + " × " + item.quantity).join(", "), dateLabel(order.created_at)));
  }).catch((error) => { $("[data-order-list]").replaceChildren(element("p", error.message, "notice")); });
  api("/api/session").then(({last_viewed, search_history}) => {
    const show = (selector, items, build) => {
      const list = $(selector);
      list.replaceChildren(...(items.length ? items.map((item) => {
        const li = element("li");
        li.append(build(item));
        return li;
      }) : [element("li", "Пока пусто", "subtle")]));
    };
    show("[data-recent-views]", last_viewed, (tour) => link(tour.name, tour.url));
    show("[data-recent-search]", search_history, (query) => link(query, "/search/?q=" + encodeURIComponent(query)));
  }).catch((error) => { $("[data-recent-views]").replaceChildren(element("li", error.message, "notice")); });
}

function matchPasswords(form) {
  $$("[data-match]", form).forEach((confirm) => {
    const first = form.elements.namedItem(confirm.dataset.match);
    confirm.setCustomValidity(confirm.value && first.value !== confirm.value ? "Пароли не совпадают." : "");
  });
}

$$("[data-api-form]").forEach((form) => {
  form.addEventListener("input", () => matchPasswords(form));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    matchPasswords(form);
    if (!form.reportValidity()) return;
    const button = $('button[type="submit"]', form);
    const status = $("[data-form-status]", form);
    const path = form.dataset.apiForm;
    const data = Object.fromEntries(new FormData(form));
    delete data.csrfmiddlewaretoken;
    if (data.consent !== undefined) data.consent = form.elements.consent.checked;
    button.disabled = true;
    notice(status, "", false);
    try {
      if (path === "/api/login") await initCart;
      const result = await api(path, form.dataset.method, data);
      if (result.redirect) {
        if (path === "/api/login") {
          removeCache(guestKey);
          const next = new URLSearchParams(location.search).get("next");
          if (next === "/cart/") { location.assign(next); return; }
        }
        location.assign(result.redirect);
        return;
      }
      notice(status, form.dataset.success, true);
      if (path === "/api/profile") {
        const heading = $(".account-heading h2");
        const topName = $(".top-name");
        const initial = $(".top-account .initial");
        if (heading) heading.textContent = "Добро пожаловать, " + result.profile.name;
        if (topName) topName.textContent = result.profile.name;
        if (initial) initial.textContent = result.profile.name[0].toUpperCase();
        form.elements.name.value = result.profile.name;
        form.elements.email.value = result.profile.email;
      } else {
        form.reset();
        matchPasswords(form);
      }
      if (path === "/api/feedback") refreshFeedback();
      refreshActivity();
    } catch (error) {
      notice(status, error.message, false);
    } finally {
      button.disabled = false;
    }
  });
});

const logout = $("[data-logout]");
if (logout) {
  logout.addEventListener("click", async () => {
    logout.disabled = true;
    try {
      const result = await api("/api/logout", "POST", {});
      removeCache(key);
      location.assign(result.redirect);
    } catch (error) {
      toast(error.message);
      logout.disabled = false;
    }
  });
}

const results = $("[data-search-results]");
if (results && results.dataset.query) {
  const status = $("[data-search-status]");
  api("/api/search?q=" + encodeURIComponent(results.dataset.query)).then(({items}) => {
    status.textContent = items.length ? "Найдено туров: " + items.length : "По этому запросу ничего не найдено.";
    items.forEach((tour) => {
      const card = element("article", null, "tour-card");
      const art = link(null, tour.url, "tour-art");
      art.setAttribute("aria-label", tour.name);
      if (tour.image) {
        const image = element("img");
        image.src = tour.image;
        image.alt = "";
        art.append(image);
      }
      art.append(element("span", tour.category));
      const body = element("div", null, "tour-body");
      const heading = element("h3");
      heading.append(link(tour.name, tour.url));
      const bottom = element("div", null, "tour-bottom");
      const cost = element("span");
      cost.append(element("small", "За туриста"), element("strong", price(tour.price)));
      bottom.append(cost, link("Подробнее", tour.url, "button outline"));
      body.append(heading, element("p", tour.short_description), bottom);
      card.append(art, body);
      results.append(card);
    });
  }).catch((error) => { status.textContent = error.message; });
}

$$("[data-slider]").forEach((slider) => {
  const slides = $$("[data-slide]", slider);
  const dots = $$("[data-slide-index]", slider);
  let active = 0;
  function move(index) {
    active = (index + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== active; });
    dots.forEach((dot, i) => { dot.setAttribute("aria-pressed", String(i === active)); });
  }
  dots.forEach((dot, index) => dot.addEventListener("click", () => move(index)));
  $$("[data-slide-step]", slider).forEach((button) => {
    button.addEventListener("click", () => move(active + Number(button.dataset.slideStep)));
  });
  slider.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    move(active + (event.key === "ArrowRight" ? 1 : -1));
  });
});

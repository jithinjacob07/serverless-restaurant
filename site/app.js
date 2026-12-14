{
  const API = window.API_URL;
  const $ = (id) => document.getElementById(id);
  const rupees = (n) => `₹${Number(n).toLocaleString("en-IN")}`;
  const STEPS = [
    ["received", "Received"],
    ["preparing", "Preparing"],
    ["out_for_delivery", "On the way"],
    ["delivered", "Delivered"],
  ];

  let menu = {}; // id -> item
  let categories = {};
  const cart = new Map(); // id -> qty
  try {
    JSON.parse(localStorage.getItem("cart") || "[]").forEach(([id, q]) => cart.set(id, q));
  } catch {}

  const saveCart = () => {
    try {
      localStorage.setItem("cart", JSON.stringify([...cart]));
    } catch {}
  };

  async function call(path, options = {}) {
    const res = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...options });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  const el = (tag, props = {}, ...kids) => {
    const n = Object.assign(document.createElement(tag), props);
    n.append(...kids);
    return n;
  };

  function renderMenu() {
    const vegOnly = $("vegOnly").checked;
    const out = [];
    for (const [cat, items] of Object.entries(categories)) {
      const shown = items.filter((i) => !vegOnly || i.veg);
      if (!shown.length) continue;
      out.push(el("h3", { className: "cat", textContent: cat }));
      out.push(
        el(
          "div",
          { className: "grid" },
          ...shown.map((i) => {
            const qty = cart.get(i.id) || 0;
            const control = qty
              ? el(
                  "div",
                  { className: "stepper" },
                  el("button", { textContent: "−", ariaLabel: `Remove one ${i.name}`, onclick: () => setQty(i.id, qty - 1) }),
                  el("span", { textContent: qty }),
                  el("button", { textContent: "+", ariaLabel: `Add one ${i.name}`, onclick: () => setQty(i.id, qty + 1) })
                )
              : el("button", { className: "add", textContent: "Add", onclick: () => setQty(i.id, 1) });
            return el(
              "article",
              { className: "dish" },
              el("h3", {}, el("span", { className: i.veg ? "dot" : "dot nv", title: i.veg ? "Veg" : "Non-veg" }), i.name),
              el("p", { textContent: i.description }),
              el("div", { className: "row" }, el("strong", { textContent: rupees(i.price) }), control)
            );
          })
        )
      );
    }
    $("menuList").replaceChildren(...out);
  }

  function totals() {
    let subtotal = 0;
    for (const [id, q] of cart) subtotal += (menu[id]?.price || 0) * q;
    const delivery = subtotal === 0 || subtotal >= 500 ? 0 : 40;
    return { subtotal, delivery, total: subtotal + delivery };
  }

  function renderCart() {
    let count = 0;
    const lines = [];
    for (const [id, q] of cart) {
      const i = menu[id];
      if (!i) continue;
      count += q;
      lines.push(
        el(
          "li",
          {},
          el("span", { textContent: `${q} × ${i.name}` }),
          el("strong", { textContent: rupees(i.price * q) })
        )
      );
    }
    $("cartCount").textContent = count;
    $("cartLines").replaceChildren(...(lines.length ? lines : [el("li", { className: "muted", textContent: "Nothing yet. Add something tasty." })]));
    const t = totals();
    $("subtotal").textContent = rupees(t.subtotal);
    $("delivery").textContent = t.delivery ? rupees(t.delivery) : "Free";
    $("total").textContent = rupees(t.total);
    $("placeBtn").disabled = count === 0;
  }

  function setQty(id, q) {
    if (q <= 0) cart.delete(id);
    else cart.set(id, Math.min(q, 10));
    saveCart();
    renderMenu();
    renderCart();
  }

  function renderTracking(order) {
    const box = $("trackResult");
    if (order.status === "cancelled") {
      box.replaceChildren(el("p", { className: "error", textContent: `Order ${order.orderId} was cancelled.` }));
      return;
    }
    const at = STEPS.findIndex(([s]) => s === order.status);
    box.replaceChildren(
      el("p", { textContent: `Order ${order.orderId} for ${order.customer.name} · ${rupees(order.total)}` }),
      el(
        "ol",
        { className: "steps" },
        ...STEPS.map(([, label], i) => el("li", { className: i < at ? "done" : i === at ? "now" : "", textContent: label }))
      ),
      el("p", { className: "muted", textContent: `Last update ${new Date(order.updatedAt * 1000).toLocaleTimeString()}` })
    );
  }

  async function track(id) {
    $("trackResult").replaceChildren(el("p", { className: "muted", textContent: "Looking up your order…" }));
    try {
      renderTracking(await call(`/orders/${encodeURIComponent(id.trim().toUpperCase())}`));
    } catch (err) {
      $("trackResult").replaceChildren(el("p", { className: "error", textContent: err.message }));
    }
  }

  $("vegOnly").addEventListener("change", renderMenu);
  $("cartBtn").addEventListener("click", () => ($("drawer").hidden = false));
  $("closeCart").addEventListener("click", () => ($("drawer").hidden = true));
  $("drawer").addEventListener("click", (e) => {
    if (e.target === $("drawer")) $("drawer").hidden = true;
  });
  $("trackForm").addEventListener("submit", (e) => {
    e.preventDefault();
    track($("trackId").value);
  });

  $("orderForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("orderError").textContent = "";
    $("placeBtn").disabled = true;
    $("placeBtn").textContent = "Placing order…";
    try {
      const order = await call("/orders", {
        method: "POST",
        body: JSON.stringify({
          name: $("name").value,
          phone: $("phone").value,
          address: $("address").value,
          items: [...cart].map(([id, quantity]) => ({ id, quantity })),
        }),
      });
      cart.clear();
      saveCart();
      renderMenu();
      renderCart();
      $("orderForm").hidden = true;
      $("placed").hidden = false;
      $("placed").replaceChildren(
        el("h3", { textContent: "Order placed!" }),
        el("p", { textContent: `Your order code is ${order.orderId}. Total ${rupees(order.total)}, pay on delivery.` }),
        el("button", {
          className: "btn",
          textContent: "Track this order",
          onclick: () => {
            $("drawer").hidden = true;
            $("orderForm").hidden = false;
            $("placed").hidden = true;
            $("trackId").value = order.orderId;
            location.hash = "track";
            track(order.orderId);
          },
        })
      );
    } catch (err) {
      $("orderError").textContent = err.message;
    } finally {
      $("placeBtn").disabled = false;
      $("placeBtn").textContent = "Place order";
    }
  });

  call("/menu")
    .then((data) => {
      categories = data.categories;
      Object.values(categories).flat().forEach((i) => (menu[i.id] = i));
      $("menuStatus").hidden = true;
      renderMenu();
      renderCart();
    })
    .catch(() => {
      $("menuStatus").textContent = "Couldn't load the menu. Check that config.js points at the deployed API.";
    });
  renderCart();
}

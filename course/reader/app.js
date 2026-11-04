(() => {
  const data = window.COURSE_DATA;
  const nav = document.getElementById("nav");
  const reader = document.getElementById("reader");

  if (!data || !Array.isArray(data.days)) {
    reader.innerHTML = "<p class='loading'>Нет data.js. Запустите <code>python course/reader/build_site.py</code>.</p>";
    return;
  }

  function renderBlocks(nodes) {
    if (!nodes || !nodes.length) return "";
    return nodes
      .map((n) => {
        if (n.type === "p") return `<p>${n.html}</p>`;
        if (n.type === "quote") return `<blockquote class="quote">${n.html}</blockquote>`;
        if (n.type === "h3") return `<h3>${escapeHtml(n.text)}</h3>`;
        if (n.type === "ul") {
          return `<ul>${n.items.map((i) => `<li>${i}</li>`).join("")}</ul>`;
        }
        if (n.type === "ol") {
          return `<ol>${n.items.map((i) => `<li>${i}</li>`).join("")}</ol>`;
        }
        return "";
      })
      .join("");
  }

  function escapeHtml(s) {
    return String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function kindLabel(sec) {
    if (sec.kind === "block") return `Блок ${sec.number}`;
    if (sec.kind === "practice") return `Практика дня ${sec.number}`;
    if (sec.kind === "completion") return "Итог";
    return "Раздел";
  }

  function renderItem(item) {
    const label = item.kind === "task" ? `Задание ${item.number}` : `Ситуация ${item.number}`;
    return `
      <article class="item" data-accordion="item">
        <button type="button" class="item-toggle" aria-expanded="false">
          <div>
            <p class="sec-label">${label}</p>
            <h4 class="item-title">${escapeHtml(item.title)}</h4>
          </div>
          <span class="chev" aria-hidden="true">▾</span>
        </button>
        <div class="item-body">
          <div class="content">${renderBlocks(item.body)}</div>
        </div>
      </article>
    `;
  }

  function renderSection(sec) {
    const goal = sec.goal
      ? `<p class="sec-goal">${escapeHtml(sec.goal)}</p>`
      : "";
    const items =
      sec.kind === "practice" && sec.items && sec.items.length
        ? sec.items.map(renderItem).join("")
        : "";
    return `
      <article class="sec ${escapeHtml(sec.kind)}" data-accordion="sec">
        <button type="button" class="sec-toggle" aria-expanded="false">
          <div>
            <p class="sec-label">${kindLabel(sec)}</p>
            <h3 class="sec-title">${escapeHtml(sec.title)}</h3>
            ${goal}
          </div>
          <span class="chev" aria-hidden="true">▾</span>
        </button>
        <div class="sec-body">
          <div class="content">${renderBlocks(sec.body)}</div>
          ${items}
        </div>
      </article>
    `;
  }

  nav.innerHTML = data.days
    .map(
      (d) =>
        `<a href="#day-${d.day}" data-day="${d.day}">День ${d.day}</a>`
    )
    .join("");

  reader.innerHTML = data.days
    .map((d, idx) => {
      const open = idx === 0 ? " open" : "";
      const expanded = idx === 0 ? "true" : "false";
      return `
        <article class="day${open}" id="day-${d.day}" data-accordion="day" style="animation-delay:${idx * 30}ms">
          <button type="button" class="day-toggle" aria-expanded="${expanded}">
            <div>
              <p class="day-kicker">День ${d.day}</p>
              <h2 class="day-title">${escapeHtml(d.title)}</h2>
              ${d.goal ? `<p class="day-goal">${escapeHtml(d.goal)}</p>` : ""}
            </div>
            <span class="chev" aria-hidden="true">▾</span>
          </button>
          <div class="day-body">
            ${d.sections.map(renderSection).join("")}
          </div>
        </article>
      `;
    })
    .join("");

  function setOpen(el, open) {
    el.classList.toggle("open", open);
    const btn = el.querySelector(":scope > button");
    if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
  }

  reader.addEventListener("click", (e) => {
    const btn = e.target.closest("button.day-toggle, button.sec-toggle, button.item-toggle");
    if (!btn || !reader.contains(btn)) return;
    const box = btn.parentElement;
    setOpen(box, !box.classList.contains("open"));
  });

  document.getElementById("expand-all").addEventListener("click", () => {
    reader.querySelectorAll("[data-accordion]").forEach((el) => setOpen(el, true));
  });

  document.getElementById("collapse-all").addEventListener("click", () => {
    reader.querySelectorAll("[data-accordion]").forEach((el) => setOpen(el, false));
  });

  const links = [...nav.querySelectorAll("a")];
  function syncNav() {
    const y = window.scrollY + 120;
    let current = links[0];
    for (const a of links) {
      const el = document.getElementById(`day-${a.dataset.day}`);
      if (el && el.offsetTop <= y) current = a;
    }
    links.forEach((a) => a.classList.toggle("active", a === current));
  }

  nav.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-day]");
    if (!a) return;
    e.preventDefault();
    const day = document.getElementById(`day-${a.dataset.day}`);
    if (!day) return;
    setOpen(day, true);
    day.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  window.addEventListener("scroll", syncNav, { passive: true });
  syncNav();
})();

/* Chen Weirui — site behaviour for the static pages built by tools/build_site.py.
   Language switch (中 ⇄ EN, remembered), phone menu, slideshow, lightbox,
   portfolio/exhibition filters (#matchstick, #solo …), reveal-on-scroll. */
{
  const root = document.documentElement;
  const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
                  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };

  /* ---------- language ---------- */
  function setLang(l) {
    root.setAttribute("data-lang", l);
    root.lang = l === "zh" ? "zh-CN" : "en";
    document.title = root.getAttribute("data-title-" + l) || document.title;
    document.querySelectorAll(".lang [data-setlang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.setlang === l)));
    store.set("wc-lang", l);
  }
  setLang(root.getAttribute("data-lang") === "en" ? "en" : "zh");
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-setlang]");
    if (b) setLang(b.dataset.setlang);
  });

  /* ---------- light / dark ----------
     Follows the device setting until the visitor flips the switch; their choice
     is remembered ("wc-theme") and applied before paint by the inline <head> script. */
  const darkMQ = matchMedia("(prefers-color-scheme: dark)");
  const themeBtn = document.querySelector(".theme-toggle");
  const isDark = () => { const t = root.getAttribute("data-theme"); return t ? t === "dark" : darkMQ.matches; };
  const syncTheme = () => themeBtn && themeBtn.setAttribute("aria-checked", String(isDark()));
  syncTheme();
  darkMQ.addEventListener("change", syncTheme);
  themeBtn?.addEventListener("click", () => {
    const t = isDark() ? "light" : "dark";
    root.setAttribute("data-theme", t);
    store.set("wc-theme", t);
    syncTheme();
  });

  /* ---------- header + phone menu ---------- */
  const header = document.querySelector(".site-header");
  const toggle = document.querySelector(".nav-toggle");
  const closeMenu = () => { document.body.classList.remove("menu-open"); toggle.setAttribute("aria-expanded", "false"); };
  toggle.addEventListener("click", () => toggle.setAttribute("aria-expanded", String(document.body.classList.toggle("menu-open"))));
  document.querySelectorAll(".nav-links a").forEach((a) => a.addEventListener("click", closeMenu));
  matchMedia("(min-width: 861px)").addEventListener("change", (m) => m.matches && closeMenu());
  addEventListener("scroll", () => header.classList.toggle("scrolled", scrollY > 8), { passive: true });
  document.querySelector("[data-top]")?.addEventListener("click", (e) => { e.preventDefault(); scrollTo({ top: 0, behavior: "smooth" }); });
  const y = document.getElementById("year"); if (y) y.textContent = new Date().getFullYear();

  /* ---------- reveal ---------- */
  const io = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((en) => {
    if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
  }), { rootMargin: "0px 0px -6% 0px" }) : null;
  document.querySelectorAll(".reveal").forEach((el) => (io ? io.observe(el) : el.classList.add("in")));

  /* ---------- exhibition wall label (home) ----------
     The build writes the status for its own date; this refreshes it for the visitor's date:
     before "start" → opening soon + "opens in n days", start…end → now on view + "closes in
     n days" ("last day" on the end date), after → recent exhibition. Dates are whole days in the visitor's time zone. */
  const wl = document.querySelector(".w-label[data-start][data-end]");
  if (wl && wl.dataset.start && wl.dataset.end) {
    const day = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
    const t = new Date(), today = new Date(t.getFullYear(), t.getMonth(), t.getDate());
    const start = day(wl.dataset.start), end = day(wl.dataset.end), D = 864e5;
    let [st, n, tpl] = today < start ? ["soon", Math.round((start - today) / D), "opensIn"]
      : today <= end ? ["now", Math.round((end - today) / D), ""] : ["recent", 0, ""];
    if (st === "now") tpl = n ? "closesIn" : "lastDay";
    wl.dataset.status = st;
    wl.querySelectorAll("[data-s]").forEach((s) => { s.hidden = s.dataset.s !== st; });
    const c = wl.querySelector(".wl-count");
    c.hidden = !tpl;
    if (tpl) c.innerHTML = ["zh", "en"].map((l) => `<span class="${l}">${wl.getAttribute(`data-${tpl.toLowerCase()}-${l}`).replace("{n}", n)}</span>`).join("");
  }

  /* ---------- filters (portfolio / exhibitions) ---------- */
  const box = document.querySelector("[data-filterable]");
  if (box) {
    const links = [...box.querySelectorAll("[data-filter]")], keys = links.map((a) => a.dataset.filter);
    const apply = () => {
      const f = keys.includes(location.hash.slice(1)) ? location.hash.slice(1) : "all";
      links.forEach((a) => a.setAttribute("aria-current", String(a.dataset.filter === f)));
      box.querySelectorAll("[data-tags]").forEach((el) => { el.hidden = !el.dataset.tags.split(" ").includes(f); });
    };
    addEventListener("hashchange", apply);
    apply();
  }

  /* ---------- slideshow ---------- */
  const hero = document.querySelector(".hero");
  if (hero) {
    const track = hero.querySelector(".track"), n = track.children.length;
    const caps = [...hero.querySelectorAll(".hero-cap")], dots = [...hero.querySelectorAll(".dots button")];
    let idx = 0, timer = 0, raf = 0;
    const go = (i) => { idx = (i + n) % n; track.scrollTo({ left: idx * track.clientWidth, behavior: "smooth" }); };
    const sync = () => {
      idx = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
      caps.forEach((c, k) => { c.hidden = k !== idx; });
      dots.forEach((d, k) => d.setAttribute("aria-current", String(k === idx)));
    };
    const stop = () => clearInterval(timer);
    const play = () => { stop(); if (!matchMedia("(prefers-reduced-motion: reduce)").matches) timer = setInterval(() => { if (!document.hidden) go(idx + 1); }, 6500); };
    track.addEventListener("scroll", () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(sync); }, { passive: true });
    hero.querySelector(".prev").addEventListener("click", () => { stop(); go(idx - 1); });
    hero.querySelector(".next").addEventListener("click", () => { stop(); go(idx + 1); });
    dots.forEach((d, k) => d.addEventListener("click", () => { stop(); go(k); }));
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); stop(); go(idx + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); stop(); go(idx - 1); }
    });
    hero.addEventListener("pointerenter", stop);
    hero.addEventListener("pointerleave", play);
    hero.addEventListener("focusin", stop);
    sync(); play();
  }

  /* ---------- lightbox ---------- */
  const lb = document.getElementById("lightbox");
  const main = document.querySelector("main");
  if (lb && main) {
    const img = lb.querySelector("img"), cap = lb.querySelector("figcaption");
    let list = [], i = 0, back = null;
    const show = (k) => { i = (k + list.length) % list.length; const el = list[i]; img.src = el.dataset.zoom; img.alt = el.dataset.cap || ""; cap.textContent = `${el.dataset.cap || ""}   ${i + 1} / ${list.length}`; };
    const open = (el) => { list = [...main.querySelectorAll("[data-zoom]")]; back = el; lb.hidden = false; document.body.style.overflow = "hidden"; show(list.indexOf(el)); lb.querySelector(".lb-close").focus(); };
    const close = () => { lb.hidden = true; document.body.style.overflow = ""; img.removeAttribute("src"); back?.focus(); };
    main.querySelectorAll("[data-zoom]").forEach((z) => { z.tabIndex = 0; z.setAttribute("role", "button"); z.setAttribute("aria-label", "查看大图 / View larger"); });
    main.addEventListener("click", (e) => { const z = e.target.closest("[data-zoom]"); if (z && !e.target.closest("a")) open(z); });
    main.addEventListener("keydown", (e) => { const z = e.target.closest?.("[data-zoom]"); if (z && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(z); } });
    lb.querySelector(".lb-close").addEventListener("click", close);
    lb.querySelector(".lb-prev").addEventListener("click", () => show(i - 1));
    lb.querySelector(".lb-next").addEventListener("click", () => show(i + 1));
    lb.addEventListener("click", (e) => { if (e.target === lb) close(); });
    document.addEventListener("keydown", (e) => {
      if (lb.hidden) { if (e.key === "Escape") closeMenu(); return; }
      if (e.key === "Escape") close();
      if (e.key === "ArrowRight") show(i + 1);
      if (e.key === "ArrowLeft") show(i - 1);
    });
  }
}

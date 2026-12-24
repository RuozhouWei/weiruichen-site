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
    // labels and alt text written by the build as data-zh-<attr> / data-en-<attr> (tr() in build_site.py)
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      for (const a of [...el.attributes]) if (a.name.startsWith(`data-${l}-`)) el.setAttribute(a.name.slice(8), a.value);
    });
    store.set("wc-lang", l);
  }
  setLang(root.getAttribute("data-lang") === "en" ? "en" : "zh");
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-setlang]");
    if (b) setLang(b.dataset.setlang);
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

  /* ---------- exhibitions strip (home) ----------
     The build writes each show's status for its own date; this refreshes it for the visitor's date:
     before "start" → opening soon + "opens in n days", start…end → now on view + "closes in
     n days" ("last day" on the end date), after → recent exhibition. Dates are whole days in the visitor's time zone. */
  document.querySelectorAll(".show-line[data-start][data-end]").forEach((wl) => {
    if (!wl.dataset.start || !wl.dataset.end) return;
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
  });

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

  /* ---------- artwork page: centre photos only on short windows ----------
     If the window is tall enough to show the photos and the "More from this series" heading
     together, nothing changes. Otherwise html.plates-center gives each photo a screen-high box
     with the photo centred in it (see site.css). Re-checked when the window is resized. */
  const work = document.querySelector(".work");
  if (work) {
    const more = document.querySelector(".work ~ .page-head .sec");
    const check = () => {
      root.classList.remove("plates-center");
      if (innerWidth <= 900) return;
      const end = (more || work).getBoundingClientRect().bottom + scrollY;
      root.classList.toggle("plates-center", end > innerHeight);
    };
    let rt = 0;
    addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(check, 150); });
    check();
  }

  /* ---------- slideshow ---------- */
  const hero = document.querySelector(".hero");
  if (hero) {
    const track = hero.querySelector(".track"), n = track.children.length;
    const caps = [...hero.querySelectorAll(".hero-cap")], dots = [...hero.querySelectorAll(".dots button")];
    const capsBox = hero.querySelector(".hero-caps"), pauseBtn = hero.querySelector(".hero-pause");
    let idx = 0, timer = 0, raf = 0, userPaused = false;
    const go = (i) => { idx = (i + n) % n; track.scrollTo({ left: idx * track.clientWidth, behavior: "smooth" }); };
    // Autoplay: each slide gets 6.5s, timed from when it becomes current (so a manual swipe
    // or arrow click gives the new slide its full time before the next change).
    const DWELL = 5000;
    const schedule = () => { clearTimeout(timer); timer = setTimeout(() => (document.hidden ? schedule() : go(idx + 1)), DWELL); };
    const sync = () => {
      const was = idx;
      idx = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
      caps.forEach((c, k) => { c.hidden = k !== idx; });
      dots.forEach((d, k) => d.setAttribute("aria-current", String(k === idx)));
      if (idx !== was && hero.classList.contains("playing")) schedule();
    };
    // While it plays, captions are not announced (a screen reader would be interrupted every few
    // seconds); once stopped, a changed caption is read out.
    const stop = () => { clearTimeout(timer); hero.classList.remove("playing"); capsBox.setAttribute("aria-live", "polite"); };
    const play = (force) => {
      stop();
      if (userPaused || (!force && matchMedia("(prefers-reduced-motion: reduce)").matches)) return;
      hero.classList.add("playing");
      capsBox.setAttribute("aria-live", "off");
      schedule();
    };
    // Pause / Play: the visitor's choice holds until they press it again.
    pauseBtn?.addEventListener("click", () => {
      userPaused = hero.classList.contains("playing");
      userPaused ? stop() : play(true);
    });
    track.addEventListener("scroll", () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(sync); }, { passive: true });
    // Arrows, segments and swipes change the slide without pausing; the new slide gets its full DWELL.
    hero.querySelector(".prev").addEventListener("click", () => go(idx - 1));
    hero.querySelector(".next").addEventListener("click", () => go(idx + 1));
    dots.forEach((d, k) => d.addEventListener("click", () => go(k)));
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); go(idx + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); go(idx - 1); }
    });
    // No pause on mouse hover. Keyboard users tabbing into the slideshow still pause it
    // (a way to stop moving content), and it resumes when focus leaves.
    hero.addEventListener("focusin", (e) => { if (e.target.matches(":focus-visible")) stop(); });
    hero.addEventListener("focusout", (e) => { if (!hero.contains(e.relatedTarget)) play(); });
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
    main.querySelectorAll("[data-zoom]").forEach((z) => {
      z.tabIndex = 0; z.setAttribute("role", "button");
      z.dataset.zhAriaLabel = "查看大图"; z.dataset.enAriaLabel = "View larger"; z.setAttribute("data-i18n", "");
      z.setAttribute("aria-label", root.getAttribute("data-lang") === "en" ? "View larger" : "查看大图");
    });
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

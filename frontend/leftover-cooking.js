/* Leftover cooking animations. Provides window.LeftoverAnimations:

   playIntro(opts)          Intro when the page loads: vegetables fall into a pot, the lid
                            closes, steam rises, then "Leftover." and the slogan appear and the
                            intro fades out. Starts by itself when this script tag has
                            data-auto-intro. Click or any key skips it. Returns a Promise.
                            opts: title, tagline, duration (ms).

   showCooking(opts)        Shows the cooking indicator: a spoon stirs a bubbling soup, messages
                            change, a progress bar fills. Returns hide(), which removes it again
                            (safe to call more than once; returns a Promise).
                            hide.setMessages(list) swaps the messages while it is shown.
                            opts: target (element; without it the indicator covers the page),
                            messages, minVisible (ms), slowAfter (ms), slowNote, messageEvery (ms).
                            Only one indicator per target: a second call returns the first hide().

   withCooking(work, opts)  Shows the indicator until `work` (a Promise or a function that
                            returns one) is settled, also when it fails. Returns its result.

   With prefers-reduced-motion the intro is skipped and the indicator does not move; its
   messages and progress still change. Plain JS, no dependencies. */

(function () {
  "use strict";

  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const DEFAULTS = {
    intro: {
      title: "Leftover",
      tagline: "Cook with what you already have.",
      duration: 2700
    },
    cooking: {
      target: null,
      messages: [
        "Checking what is in your fridge…",
        "Stirring the pot…",
        "Tasting and seasoning…"
      ],
      minVisible: 700,
      slowAfter: 9000,
      slowNote: "This is taking a little longer than usual. Hang on…",
      messageEvery: 2400
    }
  };

  let uid = 0;

  // The pot as inline SVG. Parts that only the intro uses (lid, vegetables) or only the
  // cooking indicator uses (spoon, bubbles) are hidden by CSS in the other one.
  function potSVG() {
    uid += 1;
    const grad = `lo-soup-${uid}`;
    const clip = `lo-clip-${uid}`;
    return `
<svg class="lo-pot-svg" viewBox="0 0 220 180" aria-hidden="true" focusable="false">
  <defs>
    <linearGradient id="${grad}" x1="0" y1="0" x2="1" y2="1">
      <stop class="lo-soup-a" offset="0"/>
      <stop class="lo-soup-b" offset="1"/>
    </linearGradient>
    <clipPath id="${clip}"><ellipse cx="110" cy="97" rx="64" ry="7.5"/></clipPath>
  </defs>
  <g class="lo-steam">
    <path d="M86 52 q-8 -10 0 -20 q8 -10 0 -20"/>
    <path d="M110 46 q-8 -10 0 -20 q8 -10 0 -20"/>
    <path d="M134 52 q-8 -10 0 -20 q8 -10 0 -20"/>
  </g>
  <ellipse class="lo-shadow" cx="110" cy="163" rx="74" ry="7"/>
  <rect class="lo-handle" x="12" y="101" width="28" height="12" rx="6"/>
  <rect class="lo-handle" x="180" y="101" width="28" height="12" rx="6"/>
  <path class="lo-body" d="M34 96 L40 140 Q42 156 60 156 L160 156 Q178 156 180 140 L186 96 Z"/>
  <path class="lo-shine" d="M48 104 L52 138 Q53 146 60 147 L64 147 L58 104 Z"/>
  <ellipse class="lo-rim" cx="110" cy="96" rx="78" ry="13"/>
  <ellipse class="lo-inside" cx="110" cy="96" rx="70" ry="9.5"/>
  <ellipse cx="110" cy="97" rx="64" ry="7.5" fill="url(#${grad})"/>
  <g clip-path="url(#${clip})">
    <circle class="lo-bubble" cx="86" cy="98" r="4"/>
    <circle class="lo-bubble" cx="126" cy="97" r="3"/>
    <circle class="lo-bubble" cx="104" cy="99" r="5"/>
    <circle class="lo-bubble" cx="142" cy="98" r="3"/>
  </g>
  <g class="lo-veg lo-veg-1">
    <circle cx="90" cy="82" r="11" fill="#e8553f"/>
    <path d="M86 72 l4 3 4 -3" fill="none" stroke="#3d7a0a" stroke-width="3" stroke-linecap="round"/>
  </g>
  <g class="lo-veg lo-veg-2">
    <circle cx="126" cy="82" r="10" fill="#ff9f0a"/>
    <circle cx="126" cy="82" r="5" fill="#ffc266"/>
  </g>
  <g class="lo-veg lo-veg-3">
    <ellipse cx="108" cy="80" rx="13" ry="6" fill="#86c232" transform="rotate(-25 108 80)"/>
  </g>
  <g class="lo-veg lo-veg-4">
    <circle cx="142" cy="84" r="7" fill="#f3e3c3"/>
  </g>
  <g class="lo-spoon"><line x1="110" y1="96" x2="154" y2="20"/></g>
  <g class="lo-lid">
    <path d="M29 98 Q110 48 191 98 A81 10 0 0 1 29 98 Z"/>
    <rect class="lo-knob" x="100" y="63" width="20" height="10" rx="5"/>
  </g>
</svg>`;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  /* ---------- 1. Intro ---------- */

  let introPromise = null;

  function playIntro(opts = {}) {
    if (introPromise) return introPromise; // once per page load
    const o = { ...DEFAULTS.intro, ...opts };
    const root = document.documentElement;
    const cleanUp = () => root.classList.remove("lo-intro-pending", "lo-intro-active");

    if (reducedMotion()) {
      cleanUp();
      introPromise = Promise.resolve();
      return introPromise;
    }

    const intro = el("div", "lo-intro");
    intro.setAttribute("aria-hidden", "true"); // decorative; the page below is the content
    const stage = el("div", "lo-intro-stage");
    stage.innerHTML = potSVG();
    const brand = el("div", "lo-brand");
    const word = el("span", "lo-word", o.title);
    word.append(el("span", "lo-dot", "."));
    brand.append(word, el("span", "lo-tagline", o.tagline));
    stage.append(brand);
    intro.append(stage);
    document.body.append(intro);
    root.classList.add("lo-intro-active");
    root.classList.remove("lo-intro-pending");

    introPromise = new Promise((resolve) => {
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        intro.removeEventListener("click", finish);
        window.removeEventListener("keydown", finish);
        intro.classList.add("is-leaving");
        cleanUp(); // the page is usable while the intro fades
        setTimeout(() => {
          intro.remove();
          resolve();
        }, 460);
      };
      const timer = setTimeout(finish, o.duration);
      intro.addEventListener("click", finish);
      window.addEventListener("keydown", finish);
    });
    return introPromise;
  }

  /* ---------- 2. Cooking indicator ---------- */

  const active = new Map(); // host element -> hide()

  function showCooking(opts = {}) {
    const o = { ...DEFAULTS.cooking, ...opts };
    const host = o.target || document.body;
    if (active.has(host)) return active.get(host); // never two indicators in one place

    let messages = Array.isArray(o.messages) && o.messages.length ? o.messages : DEFAULTS.cooking.messages;
    const box = el("div", `lo-cooking ${o.target ? "is-inline" : "is-overlay"}`);
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    box.insertAdjacentHTML("afterbegin", potSVG());
    const message = el("p", "lo-message", messages[0]);
    const progress = el("div", "lo-progress");
    progress.setAttribute("aria-hidden", "true");
    const bar = el("span", "lo-progress-bar");
    progress.append(bar);
    const slow = el("p", "lo-slow", o.slowNote || "");
    box.append(message, progress, slow);
    host.append(box);

    const started = performance.now();
    let index = 0;

    const showMessage = (text) => {
      if (reducedMotion()) {
        message.textContent = text;
        return;
      }
      message.classList.add("is-changing");
      setTimeout(() => {
        message.textContent = text;
        message.classList.remove("is-changing");
      }, 220);
    };
    const nextMessage = () => {
      if (messages.length < 2) return;
      index = (index + 1) % messages.length;
      showMessage(messages[index]);
    };
    const messageTimer = setInterval(nextMessage, o.messageEvery);

    // The bar never claims to know the end: it approaches 92% and only fills on hide().
    const pace = Math.max(o.slowAfter, 3000);
    const tick = () => {
      const t = performance.now() - started;
      bar.style.width = `${(92 * (1 - Math.exp(-t / pace))).toFixed(1)}%`;
    };
    tick();
    const progressTimer = setInterval(tick, 400);
    const slowTimer = o.slowNote ? setTimeout(() => box.classList.add("is-slow"), o.slowAfter) : null;

    let hidden = null;
    const hide = () => {
      if (hidden) return hidden;
      hidden = new Promise((resolve) => {
        const wait = Math.max(0, o.minVisible - (performance.now() - started));
        setTimeout(() => {
          clearInterval(messageTimer);
          clearInterval(progressTimer);
          clearTimeout(slowTimer);
          bar.style.width = "100%";
          box.classList.add("is-leaving");
          setTimeout(() => {
            box.remove();
            if (active.get(host) === hide) active.delete(host);
            resolve();
          }, reducedMotion() ? 0 : 300);
        }, wait);
      });
      return hidden;
    };
    hide.setMessages = (list) => {
      if (!Array.isArray(list) || !list.length || hidden) return;
      messages = list;
      index = 0;
      showMessage(messages[0]);
    };

    active.set(host, hide);
    return hide;
  }

  async function withCooking(work, opts) {
    const hide = showCooking(opts);
    try {
      return await (typeof work === "function" ? work() : work);
    } finally {
      await hide();
    }
  }

  window.LeftoverAnimations = { playIntro, showCooking, withCooking };

  // <script src="leftover-cooking.js" data-auto-intro> starts the intro right away.
  const script = document.currentScript;
  if (script && script.hasAttribute("data-auto-intro")) {
    const opts = {};
    if (script.dataset.introTitle) opts.title = script.dataset.introTitle;
    if (script.dataset.introTagline) opts.tagline = script.dataset.introTagline;
    if (document.body) playIntro(opts);
    else document.addEventListener("DOMContentLoaded", () => playIntro(opts), { once: true });
  }
})();

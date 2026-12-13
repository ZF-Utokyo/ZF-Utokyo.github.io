const navLinks = Array.from(document.querySelectorAll('.section-nav a[href^="#"]'));
const sections = navLinks
  .map((link) => document.querySelector(link.getAttribute("href")))
  .filter(Boolean);

function setActiveLink() {
  const offset = 80;
  const reached = sections.reduce((active, section) => {
    const top = section.getBoundingClientRect().top;
    return top - offset <= 0 ? section : active;
  }, sections[0]);
  const atPageEnd = window.scrollY > 0 &&
    window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
  const requested = atPageEnd && sections.find((section) => {
    const top = section.getBoundingClientRect().top;
    return window.location.hash === `#${section.id}` && top >= 0 && top < window.innerHeight;
  });
  const current = requested || reached;

  navLinks.forEach((link) => {
    const isActive = current && link.getAttribute("href") === `#${current.id}`;
    link.classList.toggle("is-active", isActive);
  });
}

const year = document.querySelector("[data-year]");
if (year) {
  year.textContent = new Date().getFullYear();
}

const companions = document.querySelector(".page-companions");
const companionMotion = matchMedia("(min-width: 1080px) and (prefers-reduced-motion: no-preference)");
let scrollFrame = 0;

function updateScroll() {
  scrollFrame = 0;
  setActiveLink();
  if (companionMotion.matches) {
    const travel = Math.min(window.scrollY * 0.09, window.innerHeight * 0.22);
    companions.style.setProperty("--companion-travel", `${travel}px`);
  }
}

function scheduleScrollUpdate() {
  if (!scrollFrame) {
    scrollFrame = requestAnimationFrame(updateScroll);
  }
}

updateScroll();
companionMotion.addEventListener("change", scheduleScrollUpdate);
window.addEventListener("resize", scheduleScrollUpdate);
window.addEventListener("scroll", scheduleScrollUpdate, { passive: true });
window.addEventListener("hashchange", scheduleScrollUpdate);

const pointerMotion = matchMedia("(any-pointer: fine) and (any-hover: hover) and (prefers-reduced-motion: no-preference) and (forced-colors: none)");
const halo = document.createElement("div");
halo.className = "pointer-halo";
halo.setAttribute("aria-hidden", "true");
halo.hidden = true;
document.body.append(halo);

function hideHalo() {
  halo.hidden = true;
}

function positionPointerEffect(effect, event) {
  effect.style.transform = `translate3d(${event.clientX}px, ${event.clientY}px, 0)`;
}

document.addEventListener("pointermove", (event) => {
  if (!pointerMotion.matches || event.pointerType !== "mouse" || event.buttons) {
    hideHalo();
    return;
  }
  positionPointerEffect(halo, event);
  const interactive = event.target.closest("a[href], button:enabled, summary");
  halo.classList.toggle("is-interactive", Boolean(interactive));
  halo.hidden = false;
}, { passive: true });

document.addEventListener("pointerdown", (event) => {
  hideHalo();
  if (!pointerMotion.matches || event.pointerType !== "mouse" || event.button !== 0) {
    return;
  }
  const ripple = document.createElement("div");
  ripple.className = "pointer-ripple";
  ripple.setAttribute("aria-hidden", "true");
  positionPointerEffect(ripple, event);
  document.body.append(ripple);
  window.setTimeout(() => ripple.remove(), 420);
}, { passive: true });

document.documentElement.addEventListener("pointerleave", hideHalo);
document.addEventListener("pointercancel", hideHalo);
window.addEventListener("blur", hideHalo);
window.addEventListener("scroll", hideHalo, { passive: true });
pointerMotion.addEventListener("change", hideHalo);

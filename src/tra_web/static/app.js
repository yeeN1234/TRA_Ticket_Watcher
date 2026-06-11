(function () {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!window.gsap || reduceMotion) {
    return;
  }

  gsap.defaults({ duration: 0.28, ease: "power2.out", overwrite: "auto" });
  gsap.from("[data-animate='panel']", {
    autoAlpha: 0,
    y: 12,
    stagger: 0.05,
  });
  gsap.from("[data-animate='stagger'] > *", {
    autoAlpha: 0,
    y: 10,
    stagger: 0.04,
    delay: 0.08,
  });
  gsap.from("[data-animate='alert']", {
    autoAlpha: 0,
    y: -8,
    duration: 0.24,
  });
})();
